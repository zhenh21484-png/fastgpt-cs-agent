# 基于 FastGPT 的电商售后客服工单 Agent — 设计文档

- 日期: 2026-08-06
- 状态: 设计已批准，待写实现计划
- 关联仓库: `C:\Users\Administrator\Desktop\ski\a\FastGPT-main`（FastGPT 开源仓库，仅作节点结构参考）

## 1. 目标与范围

构建一个"基于 FastGPT 官方云服务的电商售后客服工单 Agent"的可复现交付包。用户（电商消费者）通过对话窗口咨询订单状态、发起售后（退款/退换），Agent 据知识库与订单事实给出回复，并将需要人工跟进的售后申请落地为工单。

**在范围内**
- 在 fastgpt.io 云服务中编排工作流应用（导入 JSON 即可重建）。
- 一个公网 mock 服务提供订单查询与工单创建接口。
- 5-8 条知识库样例文档（退换货政策/SOP/FAQ）。
- 图文操作手册 + 外部 OpenAPI 调用示例。

**不在范围内**
- 接入真实 ITSM / 真实订单系统（工单系统自研新建，先落 mock）。
- 用户鉴权、多租户、生产级高可用部署。
- 真实支付通道、真实物流 API 对接。
- 训练/微调模型。

## 2. 运行形态与架构

Agent 本体跑在 fastgpt.io 云服务中。工单与订单数据来自一个我们自研的公网 mock 服务，FastGPT 云端通过 HTTP 节点调用。用户经免登录分享窗口或 iframe 进入对话；也可通过 OpenAPI `/v1/chat/completions` 嵌入外部系统。

```
[用户: 订单号 12345 + "退款怎么还没到"]
        │
        v
[fastgpt.io 云端 Agent]
  ├─ 意图分类节点(classifyQuestion)
  ├─ 工作流分支(ifElse):
  │    ├─ 查询进度 → HTTP节点调 mock /order → 组织回复
  │    ├─ 售后申请 → HTTP节点 /order 取事实 + 知识库检索退换货政策 → HTTP节点 /ticket 建单 → 回复工单号
  │    └─ 闲聊/其他 → 知识库检索 → 回复
  ├─ 知识库(退换货政策/SOP)
  └─ 引用反馈 + 运营日志
        │
        v
[公网 mock 服务]: /order  /ticket  (部署 Render)
```

分层职责：
- **mock 服务**：唯一数据源。提供订单事实与工单落库，公网可达。
- **FastGPT 云端**：编排、知识库检索、回复组织、对话运营。
- **用户入口**：分享窗口 / iframe / OpenAPI 三选一。

## 3. mock 服务接口契约

最小实现，Python/Flask，部署 Render。演示用存储为内存或 SQLite，重启可丢。

### 3.1 查询订单

```
GET /order?orderId=12345
```

成功响应（HTTP 200）：
```json
{
  "orderId": "12345",
  "status": "shipped",
  "logistics": "顺丰 SF123, 已揽件",
  "refundStatus": null,
  "amount": 299.00,
  "createdAt": "2026-08-01",
  "errMsg": null
}
```

订单不存在响应（仍 HTTP 200，下游按 status 判断）：
```json
{ "orderId": "12345", "status": "not_found", "errMsg": "订单不存在" }
```

`status` 枚举：`placed | paid | shipped | delivered | refunded | not_found`。
`refundStatus`：`null | processing | success | rejected`。

**设计约束**：订单不存在也返回 200 + `status=not_found`。原因：让 FastGPT HTTP 节点不因 4xx 报错跳异常分支，下游统一用 `{{order.status}}` 判断，工作流更稳。

### 3.2 创建工单

```
POST /ticket
Content-Type: application/json

{ "orderId": "12345", "issueType": "退款", "userDesc": "...", "classifiedIntent": "售后申请", "contact": "可选" }
```

响应（HTTP 200）：
```json
{ "ticketId": "TK-20260806-0001", "status": "open", "createdAt": "2026-08-06T10:00:00Z" }
```

工单号格式：`TK-YYYYMMDD-NNNN`，按日自增。服务内部用内存/SQLite 表存工单。

## 4. 工作流节点编排

基于 FastGPT 内置节点类型（`packages/global/core/workflow/template/system/` 下均已有定义，云端可直接使用，无需自写代码节点）。

| # | 节点模板 | 作用 | 关键配置 |
|---|---|---|---|
| 1 | `workflowStart` | 入口 | 变量 `userInput`(string)、`orderId`(string, 可选) |
| 2 | `contextExtract` | 从用户输入抽取订单号（表单字段缺失时兜底） | 抽取 `orderId` |
| 3 | `classifyQuestion` | AI 意图分类 | 输出 `查询进度`/`售后申请(退款退换)`/`其他咨询` |
| 4 | `ifElse` | 按意图三分支 | — |
| 4a | `http468` (查询分支) | `GET {MOCK_URL}/order?orderId={{orderId}}` | 输出 `order` 对象 |
| 5a | `aiChat` (查询分支) | 用订单事实组织回复 | 引用 4a 输出 |
| 4b | `http468` (售后分支) | `GET {MOCK_URL}/order?orderId={{orderId}}` 取事实 | 判断能否退款 |
| 5b | `datasetSearch` (售后分支) | 检索退换货政策 | 命中知识库 |
| 6b | `http468` (售后分支) | `POST {MOCK_URL}/ticket`，body: 订单号+问题类型+用户描述+分类 | 输出 `ticketId` |
| 7b | `aiChat` (售后分支) | 组织回复："已提交工单 #{ticketId}，依据政策：{引用}，预计 1-3 工作日" | 引用 6b + 5b |
| 4c | `datasetSearch` (其他分支) | 通用知识库检索 | — |
| 5c | `aiChat` (其他分支) | 兜底回复 | — |
| 8 | 输出节点 | 返回最终回复 + 引用 + 工单号(若有) | — |

### 4.1 订单号来源

"表单字段优先，缺失则 contextExtract 兜底"：分享窗口配置 `orderId` 引导字段；用户未填时由 `contextExtract` 节点从自然语言抽取（如"我订单号 12345 退款没到"→ 抽 `12345`）。两者都拿不到时进入兜底文案（见 4.3）。

### 4.2 知识库

独立 dataset，5b 与 4c 均指向它。`aiChat` 节点开启"引用知识库"，前端对话框展示来源并可反馈（对应 FastGPT "对话时反馈引用并可修改与删除"能力）。

### 4.3 错误处理与兜底

- HTTP 节点配响应超时 10s。
- 订单查询失败（mock 不可达 / status=not_found）：走兜底分支回复"订单查询暂时不可用，请稍后重试或联系人工"，同时仍开一个 `其他咨询` 类工单落库，避免用户失联。
- 工单创建失败：回复"系统繁忙，工单号待补，已记录您的问题"，mock 服务侧落一条待补记录。
- 订单号抽取不到：回复"请提供您的订单号，以便我们查询"，不走后续 HTTP。

## 5. 知识库内容样例

一个 dataset，约 5-8 条 markdown：

- `退换货政策.md`：7天无理由退货条件、已拆封不可退、虚拟商品不退等。
- `退款时效.md`：退款到账 1-3 工作日、原路退回。
- `物流查询SOP.md`：客服引导用户查物流、什么情况转人工。
- `常见问题FAQ.md`：发货时间、改地址窗口、发票开具。
- `转人工条件.md`：金额争议、涉及人身安全、超过 X 轮未解决 → 必须转人工。

## 6. 交付物清单

1. `docs/superpowers/specs/2026-08-06-fastgpt-ecommerce-cs-ticket-agent-design.md`（本文档，随仓库提交）。
2. `mock-service/`：可部署 mock 服务代码 + 部署说明（Render 一键 deploy）。
3. `knowledge-base/`：5-8 个 `.md` 知识库样例文档。
4. `fastgpt-app.json`：FastGPT 应用编排 JSON（导入后只需填 mock URL、API key、知识库 ID 三处变量）。
5. `guide.md`：图文操作手册 —— 注册 fastgpt.io → 导入应用 → 建知识库并上传文档 → 填 mock URL → 分享窗口测试。
6. `openapi-call-example.md`：用 `/v1/chat/completions` 从外部调用本 agent（嵌入产品留口子）。

## 7. 测试与验证清单

- mock 服务本地 `python app.py` 跑通后部署 Render，curl 验证两个接口。
- 端到端：
  1. 查询类问题能回订单状态。
  2. 售后申请能开单并回工单号。
  3. 知识库问题能带引用回复。
  4. 故意把 mock URL 改错，验证兜底文案不报错。
  5. 不提供订单号，验证引导文案触发。

## 8. 关键设计决策

- **工单落 mock 不落真实 ITSM**：用户明确选择工单系统自研新建。
- **跑官方云服务非本地部署**：插件部分受限，故工具调用一律走 HTTP 节点而非自定义运行时插件，规避云端限制。
- **订单不存在返回 200**：避免 HTTP 4xx 触发 FastGPT 异常分支，下游统一按 `status` 判断。
- **订单号表单优先 + contextExtract 兜底**：兼顾"主动引导"与"自然语言输入"两种用户习惯。
- **失败仍开单**：保证用户不因系统故障失联，工单兜底落库。
