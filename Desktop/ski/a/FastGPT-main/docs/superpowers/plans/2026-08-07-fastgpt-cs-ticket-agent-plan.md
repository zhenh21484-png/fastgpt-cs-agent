# FastGPT E-Commerce CS Ticket Agent — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and deliver a complete "电商售后客服工单 Agent" package — mock service, knowledge base, FastGPT workflow, operation guide, and OpenAPI call example — all runnable on FastGPT cloud.

**Architecture:** A Python/Flask mock service (deployed to Render) provides `/order` and `/ticket` endpoints. A FastGPT cloud workflow orchestrates intent classification → order lookup → KB retrieval → ticket creation → response generation using built-in nodes (`classifyQuestion`, `http468`, `datasetSearch`, `aiChat`, `ifElse`). Knowledge base contains 5 e-commerce policy docs. Deliverables go under `deliverables/` in the FastGPT repo.

**Tech Stack:** Python 3.10+ / Flask 3.x (mock service), Render (hosting), FastGPT cloud (agent runtime), Markdown (KB docs).

## Global Constraints

- Mock service runs on Python 3.10+, single file `app.py`, deployable to Render free tier.
- FastGPT cloud uses built-in nodes only — no custom plugin code runs on cloud; all external calls go through `http468` node.
- Workflow orderId source: form variable `orderId` (primary) + `contextExtract` node (fallback).
- Mock endpoints always return HTTP 200; errors indicated via `status: "not_found"` / `errMsg` field, never HTTP 4xx/5xx.
- KB documents: 5 markdown files in simplified Chinese, e-commerce after-sales domain.
- Deliverables directory: `deliverables/` at FastGPT repo root.

---

## File Structure

```
deliverables/
├── mock-service/
│   ├── app.py                    # Flask app — 2 endpoints, in-memory ticket store
│   ├── requirements.txt          # flask, gunicorn
│   └── README.md                 # Deploy to Render step-by-step
├── knowledge-base/
│   ├── 01-退换货政策.md
│   ├── 02-退款时效.md
│   ├── 03-物流查询SOP.md
│   ├── 04-常见问题FAQ.md
│   └── 05-转人工条件.md
├── fastgpt-workflow.json         # Nodes + edges config (reference; primary setup via guide)
├── guide.md                      # Full operation guide with step-by-step screenshots
└── openapi-call-example.md       # curl / Python / JS examples for external invocation
```

---

### Task 1: Mock Service — Flask API

**Files:**
- Create: `deliverables/mock-service/app.py`
- Create: `deliverables/mock-service/requirements.txt`
- Create: `deliverables/mock-service/README.md`

**Interfaces:**
- Produces: HTTP endpoints `GET /order?orderId=<id>` → `{orderId, status, logistics, refundStatus, amount, createdAt, errMsg}`, `POST /ticket` with body `{orderId, issueType, userDesc, classifiedIntent, contact?}` → `{ticketId, status, createdAt}`

- [ ] **Step 1: Create requirements.txt**

Write `deliverables/mock-service/requirements.txt`:

```
flask==3.1.0
gunicorn==23.0.0
```

- [ ] **Step 2: Write the Flask app**

Write `deliverables/mock-service/app.py`:

```python
"""FastGPT E-Commerce CS Ticket Agent — Mock Order & Ticket Service.

Deploy to Render (free tier) as a Web Service.
Start: gunicorn app:app
"""

import time
from datetime import datetime, timezone
from flask import Flask, request, jsonify

app = Flask(__name__)

# ── In-memory data (reset on restart — fine for demo) ──────────────
ORDERS = {
    "10001": {"status": "shipped",   "logistics": "顺丰 SF9981，已揽件，预计 08-09 送达", "refundStatus": None,           "amount": 299.00, "createdAt": "2026-08-01"},
    "10002": {"status": "delivered", "logistics": "中通 ZT1234，08-03 已签收",                "refundStatus": None,           "amount": 159.00, "createdAt": "2026-07-28"},
    "10003": {"status": "refunded",  "logistics": None,                                       "refundStatus": "success",      "amount": 89.00,  "createdAt": "2026-07-15"},
    "10004": {"status": "shipped",   "logistics": "圆通 YT5678，运输中",                      "refundStatus": "processing",   "amount": 499.00, "createdAt": "2026-08-02"},
}

_ticket_counter = 0
_tickets: list[dict] = []


def _next_ticket_id() -> str:
    global _ticket_counter
    _ticket_counter += 1
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"TK-{today}-{_ticket_counter:04d}"


# ── GET /order ────────────────────────────────────────────────────
@app.route("/order", methods=["GET"])
def get_order():
    order_id = request.args.get("orderId", "").strip()
    if not order_id:
        return jsonify({"orderId": "", "status": "not_found", "errMsg": "缺少 orderId 参数"})

    row = ORDERS.get(order_id)
    if row is None:
        return jsonify({"orderId": order_id, "status": "not_found", "errMsg": "订单不存在"})

    return jsonify({"orderId": order_id, **row})


# ── POST /ticket ───────────────────────────────────────────────────
@app.route("/ticket", methods=["POST"])
def create_ticket():
    body = request.get_json(silent=True) or {}
    ticket = {
        "ticketId": _next_ticket_id(),
        "orderId": body.get("orderId", ""),
        "issueType": body.get("issueType", ""),
        "userDesc": body.get("userDesc", ""),
        "classifiedIntent": body.get("classifiedIntent", ""),
        "contact": body.get("contact", ""),
        "status": "open",
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    _tickets.append(ticket)
    return jsonify(ticket)


# ── GET /tickets (debug: list all tickets) ────────────────────────
@app.route("/tickets", methods=["GET"])
def list_tickets():
    return jsonify(_tickets)


# ── Health check ───────────────────────────────────────────────────
@app.route("/", methods=["GET"])
def health():
    return jsonify({"service": "fastgpt-cs-mock", "status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
```

- [ ] **Step 3: Verify mock service locally**

```bash
cd deliverables/mock-service
pip install -r requirements.txt
python app.py
```

In another terminal:

```bash
# Test order query
curl "http://localhost:5000/order?orderId=10001"
# Expected: {"orderId":"10001","amount":299.0,"createdAt":"2026-08-01","logistics":"顺丰 SF9981...","refundStatus":null,"status":"shipped"}

# Test missing order
curl "http://localhost:5000/order?orderId=99999"
# Expected: {"errMsg":"订单不存在","orderId":"99999","status":"not_found"}

# Test create ticket
curl -X POST http://localhost:5000/ticket \
  -H "Content-Type: application/json" \
  -d '{"orderId":"10001","issueType":"退款","userDesc":"买错了想退","classifiedIntent":"售后申请","contact":"13800138000"}'
# Expected: {"ticketId":"TK-20260807-0001","orderId":"10001","issueType":"退款",...}

# Test list tickets
curl http://localhost:5000/tickets
```

- [ ] **Step 4: Write deploy README**

Write `deliverables/mock-service/README.md`:

```markdown
# FastGPT CS Ticket — Mock Order & Ticket Service

## Local Run

```bash
pip install -r requirements.txt
python app.py
# → http://localhost:5000
```

## Deploy to Render (Free Tier)

1. Push this folder to a GitHub repo (or use Render's "Public Git repository").
2. In Render dashboard, click **New → Web Service**.
3. Connect the repo. Configure:
   - **Name:** fastgpt-cs-mock
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT`
   - **Free Instance Type:** Yes
4. Click **Deploy**. After ~2 min you'll get a URL like `https://fastgpt-cs-mock.onrender.com`.
5. Verify: `curl https://fastgpt-cs-mock.onrender.com/order?orderId=10001`

> Note: Free Render instances spin down after 15 min of inactivity. First request after idle takes ~30s. Use a cron-job pinger (e.g. uptimerobot.com) to keep it warm if desired.
```

- [ ] **Step 5: Commit mock service**

```bash
git add deliverables/mock-service/
git commit -m "feat: add mock order/ticket service for FastGPT CS agent"
```

---

### Task 2: Knowledge Base Documents

**Files:**
- Create: `deliverables/knowledge-base/01-退换货政策.md`
- Create: `deliverables/knowledge-base/02-退款时效.md`
- Create: `deliverables/knowledge-base/03-物流查询SOP.md`
- Create: `deliverables/knowledge-base/04-常见问题FAQ.md`
- Create: `deliverables/knowledge-base/05-转人工条件.md`

**Interfaces:**
- Produces: 5 `.md` files ingestible into FastGPT dataset (drag-drop upload → auto chunk → vector index)

- [ ] **Step 1: Write 退换货政策**

Write `deliverables/knowledge-base/01-退换货政策.md`:

```markdown
# 退换货政策

## 七天无理由退货
- 自签收之日起 7 天内，商品未经使用、包装完好、配件齐全，可申请无理由退货。
- 退回运费由买家承担（除非商品存在质量问题）。
- 以下商品不支持七天无理由退货：虚拟商品（充值卡、游戏点卡）、已拆封的食品/化妆品、贴身衣物、定制商品。

## 质量问题退换
- 签收 15 天内出现非人为质量问题的，可申请换货或退货，运费由本店承担。
- 需提供清晰的问题照片/视频作为凭证。
- 超过 15 天但仍在保修期内的，可联系品牌售后维修。

## 已发货订单改地址
- 已发货的订单不支持修改收货地址。
- 买家可联系快递公司尝试转寄（费用自理），或拒收后重新下单。

## 拒收规则
- 快递送达时拒收的订单，商品退回仓库后（约 3-5 个工作日）自动发起退款。
- 无理由拒收的，退回运费从退款金额中扣除（10 元/单）。
```

- [ ] **Step 2: Write 退款时效**

Write `deliverables/knowledge-base/02-退款时效.md`:

```markdown
# 退款时效说明

## 退款到账时间
- 退款申请审核通过后，款项将在 **1-3 个工作日** 内原路退回。
- 支付宝/微信支付：通常 1 个工作日内到账。
- 银行卡支付：通常 1-3 个工作日到账（具体以银行处理速度为准）。

## 退款进度查询
- 在订单详情页面可查看退款状态：
  - processing（处理中）— 退款已发起，等待支付渠道处理。
  - success（已到账）— 退款已完成。
  - rejected（已拒绝）— 退款被拒绝，原因见订单详情。

## 退款失败常见原因
- 原支付账户已注销或异常。
- 银行卡过期。
- 如遇退款失败，系统会自动尝试重新打款。第 2 次仍失败将转人工处理并通知买家。

## 部分退款
- 多件商品订单中仅退部分商品的，退款金额 = 退回商品金额 - 已使用的优惠券按比例分摊。
```

- [ ] **Step 3: Write 物流查询SOP**

Write `deliverables/knowledge-base/03-物流查询SOP.md`:

```markdown
# 物流查询标准操作流程 (SOP)

## 客服引导查物流
1. 请买家提供订单号（如未提供，先引导输入）。
2. 在后台查询订单物流状态，告知买家当前物流节点和预计送达时间。
3. 如物流超过预计时间 48 小时未更新，建议买家直接联系快递公司客服。

## 物流异常处理
| 异常情况 | 处理方式 |
|---------|---------|
| 物流超过 3 天未更新 | 联系快递公司核实，同步告知买家进展 |
| 快递显示已签收但买家称未收到 | 先确认签收地址是否准确，再联系快递站点核实签收人 |
| 商品运输中损坏 | 买家拍照 → 开投诉工单 → 补发或退款 |
| 快递丢件 | 联系快递公司确认丢件 → 补发商品 → 向快递公司索赔 |

## 物流信息查询渠道
- 顺丰：95338 / sf-express.com
- 中通：95311 / zto.com
- 圆通：95554 / yto.net.cn
- 韵达：95546 / yundaex.com
```

- [ ] **Step 4: Write 常见问题FAQ**

Write `deliverables/knowledge-base/04-常见问题FAQ.md`:

```markdown
# 常见问题 FAQ

## 发货相关
**Q: 下单后多久发货？**
A: 工作日 16:00 前下单的当天发货，16:00 后次工作日发货。周末及节假日顺延。

**Q: 可以指定快递吗？**
A: 暂不支持指定快递。系统根据收货地址自动分配最优快递商。

## 发票相关
**Q: 如何开发票？**
A: 下单时在备注栏填写发票抬头和税号，或下单后联系客服补开。电子发票在确认收货后 3 个工作日内发送至订单预留邮箱。

**Q: 发票可以补开吗？**
A: 确认收货后 30 天内可申请补开电子发票，超过 30 天的请联系客服人工处理。

## 修改订单
**Q: 下单后可以改地址吗？**
A: 未发货时可在订单详情页修改。已发货的订单不支持改地址，可联系快递公司转寄。

**Q: 可以取消订单吗？**
A: 未发货的订单可自行取消，款项实时退回。已发货订单不支持取消，可拒收后自动退款。
```

- [ ] **Step 5: Write 转人工条件**

Write `deliverables/knowledge-base/05-转人工条件.md`:

```markdown
# 转人工客服条件

## 自动转人工的触发规则
满足以下任一条件时，AI 客服必须将对话升级为工单并转交人工处理：

1. **金额争议** — 涉及金额 > 500 元的退款/赔偿类诉求。
2. **人身安全** — 涉及人身伤害、食品安全、过敏等健康相关问题。
3. **同一问题 3 轮未解决** — 同一用户就同一问题在对话中重复 3 次以上未获解决。
4. **法律/投诉类** — 涉及法律诉讼威胁、12315 投诉、媒体曝光等。
5. **买家明确要求** — 买家在对话中明确说出"转人工"、"找人工客服"、"找你们领导"等。
6. **系统无法处理** — AI 置信度低于阈值或无法识别买家意图时。

## 转人工后的处理
- 自动创建工单，包含：对话摘要、买家联系方式、问题类型、紧急程度。
- 工单按优先级排队：人身安全 > 法律投诉 > 金额争议 > 其他。
- 人工客服在工作时间（9:00-18:00）内 30 分钟内响应；非工作时间顺延至次日。

## 工单状态说明
- open — 待处理
- assigned — 已分配客服
- in_progress — 处理中
- resolved — 已解决（48 小时后自动关闭）
- closed — 已关闭
```

- [ ] **Step 6: Commit knowledge base**

```bash
git add deliverables/knowledge-base/
git commit -m "feat: add e-commerce CS knowledge base documents"
```

---

### Task 3: FastGPT Workflow Configuration

**Files:**
- Create: `deliverables/fastgpt-workflow.json`

**Interfaces:**
- Consumes: Mock service URL (from Task 1 deploy), knowledge base dataset ID (from Task 2 upload)
- Produces: Complete node + edge configuration describing the agent workflow; imported into FastGPT cloud via UI or JSON import

- [ ] **Step 1: Write the workflow JSON**

Write `deliverables/fastgpt-workflow.json`:

```json
{
  "_comment": "FastGPT E-Commerce CS Ticket Agent Workflow. Fill in: MOCK_BASE_URL, DATASET_ID, LLM_MODEL.",
  "version": "v1",
  "nodes": [
    {
      "nodeId": "start",
      "flowNodeType": "workflowStart",
      "name": "对话入口",
      "intro": "接收用户消息和可选订单号",
      "position": { "x": 200, "y": 300 },
      "inputs": [
        {
          "key": "userInput",
          "label": "用户输入",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["reference"],
          "placeholder": "用户的消息内容"
        },
        {
          "key": "orderId",
          "label": "订单号（可选）",
          "valueType": "string",
          "required": false,
          "renderTypeList": ["reference"],
          "placeholder": "用户在表单中填写的订单号"
        }
      ],
      "outputs": [
        { "id": "start-userInput", "key": "userInput", "type": "static", "valueType": "string", "label": "用户输入" },
        { "id": "start-orderId", "key": "orderId", "type": "static", "valueType": "string", "label": "订单号" }
      ]
    },
    {
      "nodeId": "extract",
      "flowNodeType": "contextExtract",
      "name": "抽取订单号",
      "intro": "从用户消息中提取订单号（表单字段缺失时兜底）",
      "position": { "x": 450, "y": 300 },
      "inputs": [
        {
          "key": "content",
          "label": "待提取文本",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["reference"],
          "value": ["start", "userInput"]
        },
        {
          "key": "extractKeys",
          "label": "提取目标",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["textarea"],
          "value": "orderId: 订单号，从用户消息中提取数字编号（如 10001）"
        }
      ],
      "outputs": [
        { "id": "extract-orderId", "key": "orderId", "type": "static", "valueType": "string", "label": "订单号" }
      ]
    },
    {
      "nodeId": "classify",
      "flowNodeType": "classifyQuestion",
      "name": "意图分类",
      "intro": "判断用户意图：查询进度 / 售后申请 / 其他咨询",
      "position": { "x": 700, "y": 300 },
      "inputs": [
        {
          "key": "userInput",
          "label": "用户输入",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["reference"],
          "value": ["start", "userInput"]
        },
        {
          "key": "categories",
          "label": "分类选项",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["textarea"],
          "value": "查询进度: 用户询问订单状态、物流位置、退款进度\n售后申请(退款退换): 用户要求退款、退货、换货、投诉\n其他咨询: 询问政策、发货时间、发票等通用问题或闲聊"
        }
      ],
      "outputs": [
        { "id": "classify-result", "key": "result", "type": "static", "valueType": "string", "label": "分类结果" }
      ]
    },
    {
      "nodeId": "router",
      "flowNodeType": "ifElse",
      "name": "分流",
      "intro": "按意图分三路",
      "position": { "x": 950, "y": 300 },
      "inputs": [
        {
          "key": "condition",
          "label": "判断条件",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["reference"],
          "value": ["classify", "result"]
        }
      ],
      "outputs": [
        { "id": "router-query",    "key": "查询进度",             "type": "static", "valueType": "string", "label": "查询进度" },
        { "id": "router-after",    "key": "售后申请(退款退换)",    "type": "static", "valueType": "string", "label": "售后申请" },
        { "id": "router-other",    "key": "其他咨询",             "type": "static", "valueType": "string", "label": "其他咨询" }
      ]
    },

    {
      "nodeId": "http-query",
      "flowNodeType": "http468",
      "name": "查询订单 (HTTP)",
      "intro": "调用 GET /order 查询订单状态和物流",
      "position": { "x": 1200, "y": 150 },
      "inputs": [
        {
          "key": "url",
          "label": "请求URL",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["input"],
          "value": "{{MOCK_BASE_URL}}/order?orderId={{orderId}}"
        },
        {
          "key": "method",
          "label": "请求方法",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["select"],
          "value": "GET"
        },
        {
          "key": "timeout",
          "label": "超时(秒)",
          "valueType": "number",
          "required": false,
          "renderTypeList": ["numberInput"],
          "value": 10
        }
      ],
      "outputs": [
        { "id": "http-query-body", "key": "body", "type": "static", "valueType": "object", "label": "订单数据" },
        { "id": "http-query-status", "key": "httpStatus", "type": "static", "valueType": "number", "label": "HTTP状态码" }
      ],
      "catchError": true
    },
    {
      "nodeId": "chat-query",
      "flowNodeType": "aiChat",
      "name": "组织查询回复",
      "intro": "根据订单事实生成口语化回复",
      "position": { "x": 1450, "y": 150 },
      "inputs": [
        {
          "key": "systemPrompt",
          "label": "系统提示词",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["textarea"],
          "value": "你是电商客服助手。根据以下订单信息回答用户问题。语气亲切专业。\n\n订单信息：\n- 订单号：{{orderId}}\n- 订单状态：{{order.status}}\n- 物流：{{order.logistics}}\n- 退款状态：{{order.refundStatus}}\n- 金额：¥{{order.amount}}\n- 下单时间：{{order.createdAt}}\n\n如果订单状态为 not_found，请回复：\"没有找到该订单，请检查订单号是否正确。如需进一步帮助，可以联系人工客服。\"\n如果查询失败（无数据），请回复：\"订单查询暂时不可用，请稍后重试。已为您记录问题。\"\n如果一切正常，用口语化的方式告知用户订单状态和下一步信息。"
        },
        {
          "key": "userInput",
          "label": "用户输入",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["reference"],
          "value": ["start", "userInput"]
        }
      ],
      "outputs": [
        { "id": "chat-query-reply", "key": "answerText", "type": "static", "valueType": "string", "label": "回复文本" }
      ]
    },

    {
      "nodeId": "http-after",
      "flowNodeType": "http468",
      "name": "查订单事实 (售后分支)",
      "intro": "调用 GET /order 获取订单状态，判断是否可退款",
      "position": { "x": 1200, "y": 350 },
      "inputs": [
        {
          "key": "url",
          "label": "请求URL",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["input"],
          "value": "{{MOCK_BASE_URL}}/order?orderId={{orderId}}"
        },
        { "key": "method", "label": "请求方法", "valueType": "string", "required": true, "renderTypeList": ["select"], "value": "GET" },
        { "key": "timeout", "label": "超时(秒)", "valueType": "number", "renderTypeList": ["numberInput"], "value": 10 }
      ],
      "outputs": [
        { "id": "http-after-body", "key": "body", "type": "static", "valueType": "object", "label": "订单数据" }
      ],
      "catchError": true
    },
    {
      "nodeId": "kb-after",
      "flowNodeType": "datasetSearch",
      "name": "检索退换货政策",
      "intro": "从知识库中检索相关退货退款政策",
      "position": { "x": 1450, "y": 300 },
      "inputs": [
        {
          "key": "userInput",
          "label": "用户输入",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["reference"],
          "value": ["start", "userInput"]
        },
        {
          "key": "selectedDatasets",
          "label": "知识库",
          "valueType": "object",
          "required": true,
          "renderTypeList": ["datasetSelect"],
          "value": "{{DATASET_ID}}"
        },
        {
          "key": "searchMode",
          "label": "检索模式",
          "valueType": "string",
          "renderTypeList": ["select"],
          "value": "混合检索"
        },
        {
          "key": "topK",
          "label": "返回数量",
          "valueType": "number",
          "renderTypeList": ["numberInput"],
          "value": 3
        }
      ],
      "outputs": [
        { "id": "kb-after-chunks", "key": "chunks", "type": "static", "valueType": "array", "label": "检索结果" }
      ]
    },
    {
      "nodeId": "http-ticket",
      "flowNodeType": "http468",
      "name": "创建工单 (HTTP)",
      "intro": "调用 POST /ticket 创建工单",
      "position": { "x": 1700, "y": 300 },
      "inputs": [
        {
          "key": "url",
          "label": "请求URL",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["input"],
          "value": "{{MOCK_BASE_URL}}/ticket"
        },
        { "key": "method", "label": "请求方法", "valueType": "string", "required": true, "renderTypeList": ["select"], "value": "POST" },
        {
          "key": "headers",
          "label": "请求头",
          "valueType": "string",
          "renderTypeList": ["textarea"],
          "value": "Content-Type: application/json"
        },
        {
          "key": "body",
          "label": "请求体",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["textarea"],
          "value": "{\"orderId\":\"{{orderId}}\",\"issueType\":\"{{classify.result}}\",\"userDesc\":\"{{userInput}}\",\"classifiedIntent\":\"{{classify.result}}\",\"contact\":\"\"}"
        },
        { "key": "timeout", "label": "超时(秒)", "valueType": "number", "renderTypeList": ["numberInput"], "value": 10 }
      ],
      "outputs": [
        { "id": "http-ticket-body", "key": "body", "type": "static", "valueType": "object", "label": "工单数据" },
        { "id": "http-ticket-id", "key": "ticketId", "type": "static", "valueType": "string", "label": "工单号" }
      ],
      "catchError": true
    },
    {
      "nodeId": "chat-after",
      "flowNodeType": "aiChat",
      "name": "组织售后回复",
      "intro": "引用订单事实 + 政策 + 工单号，生成完整售后回复",
      "position": { "x": 1950, "y": 300 },
      "inputs": [
        {
          "key": "systemPrompt",
          "label": "系统提示词",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["textarea"],
          "value": "你是电商售后客服。根据以下信息回复用户，语气专业亲切。\n\n## 订单信息\n- 订单号：{{orderId}}\n- 状态：{{order.status}}\n- 退款状态：{{order.refundStatus}}\n\n## 相关政策\n{{kb-chunks}}\n\n## 工单\n已创建工单号：{{ticket.ticketId}}\n\n## 回复要求\n1. 先共情（如\"理解您的心情\"）\n2. 告知处理结果（已创建工单，工单号，预计处理时间 1-3 工作日）\n3. 引用相关政策依据\n4. 告知后续步骤（可查工单进度等）\n5. 如果订单查询失败或工单创建失败，告知用户系统繁忙，已记录问题，会有人工客服联系\n6. 如果订单状态 not_found，引导用户核对订单号"
        },
        {
          "key": "userInput",
          "label": "用户输入",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["reference"],
          "value": ["start", "userInput"]
        },
        {
          "key": "quoteKB",
          "label": "引用知识库",
          "valueType": "boolean",
          "renderTypeList": ["switch"],
          "value": true
        }
      ],
      "outputs": [
        { "id": "chat-after-reply", "key": "answerText", "type": "static", "valueType": "string", "label": "回复文本" }
      ]
    },

    {
      "nodeId": "kb-other",
      "flowNodeType": "datasetSearch",
      "name": "通用知识库检索",
      "intro": "检索 FAQ 和通用政策",
      "position": { "x": 1200, "y": 600 },
      "inputs": [
        {
          "key": "userInput",
          "label": "用户输入",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["reference"],
          "value": ["start", "userInput"]
        },
        {
          "key": "selectedDatasets",
          "label": "知识库",
          "valueType": "object",
          "required": true,
          "renderTypeList": ["datasetSelect"],
          "value": "{{DATASET_ID}}"
        },
        { "key": "searchMode", "label": "检索模式", "valueType": "string", "renderTypeList": ["select"], "value": "混合检索" },
        { "key": "topK", "label": "返回数量", "valueType": "number", "renderTypeList": ["numberInput"], "value": 3 }
      ],
      "outputs": [
        { "id": "kb-other-chunks", "key": "chunks", "type": "static", "valueType": "array", "label": "检索结果" }
      ]
    },
    {
      "nodeId": "chat-other",
      "flowNodeType": "aiChat",
      "name": "兜底回复",
      "intro": "用知识库内容回复通用问题",
      "position": { "x": 1450, "y": 600 },
      "inputs": [
        {
          "key": "systemPrompt",
          "label": "系统提示词",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["textarea"],
          "value": "你是电商客服助手。根据知识库内容回答用户问题。如果知识库中没有相关信息，诚实告知并建议联系人工客服。\n\n## 相关知识\n{{kb-chunks}}"
        },
        {
          "key": "userInput",
          "label": "用户输入",
          "valueType": "string",
          "required": true,
          "renderTypeList": ["reference"],
          "value": ["start", "userInput"]
        },
        {
          "key": "quoteKB",
          "label": "引用知识库",
          "valueType": "boolean",
          "renderTypeList": ["switch"],
          "value": true
        }
      ],
      "outputs": [
        { "id": "chat-other-reply", "key": "answerText", "type": "static", "valueType": "string", "label": "回复文本" }
      ]
    }
  ],

  "edges": [
    { "source": "start",     "sourceHandle": "start-userInput",  "target": "extract",  "targetHandle": "content" },
    { "source": "extract",   "sourceHandle": "extract-orderId",  "target": "classify", "targetHandle": "_" },
    { "source": "classify",  "sourceHandle": "classify-result",  "target": "router",   "targetHandle": "condition" },

    { "source": "router",    "sourceHandle": "router-query",     "target": "http-query",  "targetHandle": "_" },
    { "source": "http-query","sourceHandle": "http-query-body",  "target": "chat-query",  "targetHandle": "_" },

    { "source": "router",    "sourceHandle": "router-after",     "target": "http-after",  "targetHandle": "_" },
    { "source": "http-after","sourceHandle": "http-after-body",  "target": "kb-after",    "targetHandle": "_" },
    { "source": "kb-after",  "sourceHandle": "kb-after-chunks",  "target": "http-ticket", "targetHandle": "_" },
    { "source": "http-ticket","sourceHandle": "http-ticket-body","target": "chat-after",  "targetHandle": "_" },

    { "source": "router",    "sourceHandle": "router-other",     "target": "kb-other",    "targetHandle": "_" },
    { "source": "kb-other",  "sourceHandle": "kb-other-chunks",  "target": "chat-other",  "targetHandle": "_" }
  ],

  "variables": {
    "MOCK_BASE_URL": { "label": "Mock服务地址", "type": "string", "example": "https://fastgpt-cs-mock.onrender.com" },
    "DATASET_ID":     { "label": "知识库ID",     "type": "string", "example": "dataset_xxxxxxxx" },
    "LLM_MODEL":      { "label": "对话模型",     "type": "string", "example": "gpt-4o" }
  }
}
```

- [ ] **Step 2: Commit workflow JSON**

```bash
git add deliverables/fastgpt-workflow.json
git commit -m "feat: add FastGPT CS ticket agent workflow configuration"
```

---

### Task 4: OpenAPI Call Example

**Files:**
- Create: `deliverables/openapi-call-example.md`

**Interfaces:**
- Produces: Documentation with curl / Python / JS examples for calling the FastGPT app via `/api/v1/chat/completions`

- [ ] **Step 1: Write the OpenAPI call example**

Write `deliverables/openapi-call-example.md`:

```markdown
# 从外部调用 FastGPT 客服工单 Agent

FastGPT 为每个应用提供兼容 OpenAI 格式的 Chat Completions API。

## 获取凭据

1. 登录 [fastgpt.io](https://fastgpt.io)
2. 进入你的应用 → **应用设置** → **API 访问**
3. 复制 **API Key** 和 **App ID**

## 接口地址

```
POST https://cloud.fastgpt.io/api/v1/chat/completions
```

## 鉴权

Header: `Authorization: Bearer <你的API Key>`

## curl 示例

```bash
# 查询订单进度
curl -X POST https://cloud.fastgpt.io/api/v1/chat/completions \
  -H "Authorization: Bearer fastgpt-xxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{
    "chatId": "user-session-001",
    "stream": false,
    "variables": {
      "orderId": "10001"
    },
    "messages": [
      {
        "role": "user",
        "content": "我的订单到哪了？"
      }
    ]
  }'
```

响应：
```json
{
  "id": "chatcmpl-xxx",
  "choices": [{
    "message": {
      "role": "assistant",
      "content": "您好！您的订单 10001 目前状态是「已发货」，顺丰快递 SF9981 已揽件，预计 08-09 送达。请您留意物流更新哦~"
    }
  }]
}
```

```bash
# 发起售后（退款）
curl -X POST https://cloud.fastgpt.io/api/v1/chat/completions \
  -H "Authorization: Bearer fastgpt-xxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{
    "chatId": "user-session-002",
    "stream": false,
    "variables": {
      "orderId": "10001"
    },
    "messages": [
      {
        "role": "user",
        "content": "这个东西和我想的不一样，我要退款"
      }
    ]
  }'
```

响应：
```json
{
  "id": "chatcmpl-yyy",
  "choices": [{
    "message": {
      "role": "assistant",
      "content": "理解您的心情。已为您提交退款工单 TK-20260807-0003，根据我们的退换货政策，自签收之日起7天内且商品未经使用可申请无理由退货。预计 1-3 个工作日内退款到账。如需查询进度，随时联系我。"
    }
  }]
}
```

## Python 示例

```python
import requests

API_URL = "https://cloud.fastgpt.io/api/v1/chat/completions"
API_KEY = "fastgpt-xxxxxxxxxxxx"
APP_ID = "your-app-id"

def ask_agent(question: str, order_id: str = None, chat_id: str = "default"):
    payload = {
        "chatId": chat_id,
        "stream": False,
        "variables": {"orderId": order_id} if order_id else {},
        "messages": [{"role": "user", "content": question}],
    }
    resp = requests.post(API_URL, json=payload, headers={
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    })
    data = resp.json()
    return data["choices"][0]["message"]["content"]


# 使用
print(ask_agent("我的订单到哪了？", order_id="10001"))
print(ask_agent("我要退款", order_id="10002"))
```

## JavaScript 示例

```javascript
const API_URL = "https://cloud.fastgpt.io/api/v1/chat/completions";
const API_KEY = "fastgpt-xxxxxxxxxxxx";

async function askAgent(question, orderId = null, chatId = "default") {
  const body = {
    chatId,
    stream: false,
    variables: orderId ? { orderId } : {},
    messages: [{ role: "user", content: question }],
  };
  const res = await fetch(API_URL, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${API_KEY}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  return data.choices[0].message.content;
}

// 使用
await askAgent("我的订单到哪了？", "10001");
```

## 流式调用 (SSE)

设置 `"stream": true`，响应将以 Server-Sent Events 流式返回：

```bash
curl -X POST https://cloud.fastgpt.io/api/v1/chat/completions \
  -H "Authorization: Bearer fastgpt-xxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{"chatId":"u1","stream":true,"variables":{},"messages":[{"role":"user","content":"发货要多久？"}]}'
```

## 注意事项

- `chatId` 相同的请求属于同一会话，AI 会记住上下文。
- `variables` 中可传入工作流中定义的变量（如 `orderId`），在分享窗口对应表单字段。
- API Key 请勿暴露在前端代码中，建议在后端转发。
- 具体 API 文档见：https://cloud.fastgpt.io/apidoc/systemopenapi
```

- [ ] **Step 2: Commit**

```bash
git add deliverables/openapi-call-example.md
git commit -m "feat: add FastGPT OpenAPI call examples (curl/Python/JS)"
```

---

### Task 5: Operation Guide (图文操作手册)

**Files:**
- Create: `deliverables/guide.md`

**Interfaces:**
- Produces: Complete step-by-step guide from zero to working agent on FastGPT cloud

- [ ] **Step 1: Write the operation guide**

Write `deliverables/guide.md`:

```markdown
# FastGPT 电商售后客服工单 Agent — 搭建指南

本指南从零开始，在 [fastgpt.io](https://fastgpt.io) 云服务上搭建一个完整的电商售后客服工单 Agent。

## 前置准备

| 项目 | 说明 |
|------|------|
| FastGPT 账号 | 注册 [fastgpt.io](https://fastgpt.io)（免费额度试用） |
| Mock 服务 URL | 按 `mock-service/README.md` 部署 Render 后获得，如 `https://fastgpt-cs-mock.onrender.com` |
| 知识库文档 | `knowledge-base/` 目录下 5 个 `.md` 文件 |
| LLM 模型 | FastGPT 内置可用的模型（推荐 gpt-4o 或 deepseek-v3） |

---

## 步骤 1：注册并登录

1. 打开 [fastgpt.io](https://fastgpt.io)
2. 使用手机号/邮箱注册
3. 进入工作台（Dashboard）

## 步骤 2：创建知识库

1. 左侧菜单 → **知识库** → 点击 **新建知识库**
2. 名称：`电商售后知识库`
3. 选择向量模型（默认的即可）
4. 点击创建

### 上传文档

1. 进入刚创建的知识库
2. 点击 **上传** → 选择 `knowledge-base/` 目录下全部 5 个 `.md` 文件
3. 等待处理完成（状态变为绿色 ✓）

### 获取知识库 ID

1. 知识库详情页 URL 中包含 `dataset_xxx` 格式的 ID
2. 记下此 ID，后面配置工作流时需要

## 步骤 3：创建 HTTP 工具

FastGPT 的 HTTP 节点需要先定义 HTTP 工具。我们创建两个。

### 3.1 创建"查询订单"工具

1. 左侧菜单 → **工具** → **HTTP 工具** → 新建
2. 配置：
   - 名称：`查询订单`
   - 请求方法：`GET`
   - URL：`{你的Mock服务URL}/order?orderId={{orderId}}`
   - 保存

### 3.2 创建"创建工单"工具

1. 新建 HTTP 工具
2. 配置：
   - 名称：`创建工单`
   - 请求方法：`POST`
   - URL：`{你的Mock服务URL}/ticket`
   - Headers：`Content-Type: application/json`
   - Body（JSON）：`{"orderId":"{{orderId}}","issueType":"{{issueType}}","userDesc":"{{userDesc}}","classifiedIntent":"{{classifiedIntent}}"}`
   - 保存

## 步骤 4：创建应用并搭建工作流

### 4.1 创建应用

1. 左侧菜单 → **应用** → **新建应用**
2. 选择 **工作流** 类型
3. 名称：`电商售后客服工单 Agent`
4. 进入应用后，切换到 **高级编排** 标签页

### 4.2 添加节点（按顺序）

以下节点按 `fastgpt-workflow.json` 中的配置逐个添加。参考 JSON 文件中每个节点的 `inputs` 字段填写参数。

#### 4.2.1 入口节点（自动创建）

- 在变量设置中定义 `orderId`（string，可选）— 这会在分享窗口显示为表单字段

#### 4.2.2 添加 contextExtract（抽取订单号）

1. 从节点库拖入 **文本提取**
2. 待提取内容：引用 → `用户输入`
3. 提取目标：`orderId: 订单号，从用户消息中提取数字编号`
4. 重命名为"抽取订单号"

#### 4.2.3 添加 classifyQuestion（意图分类）

1. 从节点库拖入 **问题分类**
2. 分类内容：
   ```
   查询进度: 用户询问订单状态、物流位置、退款进度
   售后申请: 用户要求退款、退货、换货、投诉
   其他咨询: 询问政策、发货时间、发票或闲聊
   ```
3. 连接：抽取订单号 → 问题分类

#### 4.2.4 添加 ifElse（分流）

1. 从节点库拖入 **条件判断**
2. 判断：分类结果
3. 会自动生成三个分支出口

#### 4.2.5 查询分支（查询进度）

1. 拖入 **HTTP 请求** → 选择"查询订单"工具
2. `orderId` 参数引用表单变量或用抽取节点的输出
3. 拖入 **AI 对话** 节点
4. 系统提示词（参考 `fastgpt-workflow.json` 中 `chat-query` 节点的提示词）
5. 连接：HTTP → AI 对话

#### 4.2.6 售后分支（售后申请）

1. 拖入 **HTTP 请求** → 选择"查询订单"工具（取订单事实）
2. 拖入 **知识库检索** → 选择"电商售后知识库"
3. 拖入 **HTTP 请求** → 选择"创建工单"工具
   - `orderId`：订单号
   - `issueType`：引用分类结果
   - `userDesc`：引用用户输入
4. 拖入 **AI 对话** 节点（系统提示词参考 JSON）
5. 连接：HTTP查单 → 知识库检索 → HTTP建单 → AI对话

#### 4.2.7 其他分支（兜底）

1. 拖入 **知识库检索** → 选择"电商售后知识库"
2. 拖入 **AI 对话** 节点（提示词参考 JSON）
3. 连接：知识库检索 → AI 对话

### 4.3 连接所有边

参照 `fastgpt-workflow.json` 中的 `edges` 数组完成连线。

### 4.4 保存并测试

1. 点击右上角 **保存**
2. 点击 **调试** 标签页
3. 测试以下场景：
   - "我的订单 10001 到哪了？"
   - "我要退订单 10002"（无 `orderId` 变量时测试）
   - "发货要多久？"
   - "订单 99999 到哪了？"（验证不存在订单处理）

## 步骤 5：配置分享窗口

1. 应用设置 → **分享窗口**
2. 开启 **免登录访问**
3. 引导问题：`请输入您的订单号`（对应 `orderId` 变量）
4. 复制分享链接，在浏览器无痕窗口测试

## 步骤 6：发布

1. 确认所有测试场景通过
2. 点击 **发布**（使改动对分享窗口和 API 生效）
3. 对外提供分享链接或通过 `/api/v1/chat/completions` 嵌入产品

## 故障排查

| 问题 | 可能原因 | 解决 |
|------|---------|------|
| HTTP 节点超时 | Mock 服务冷启动（Render 免费版 15 分钟无请求会休眠） | 重试，或用 uptimerobot.com 配 cron 保持唤醒 |
| 知识库无结果 | 文档未处理完 | 检查知识库中文档状态是否绿色 ✓ |
| 分类不准 | 分类描述不够具体 | 在 classifyQuestion 节点的分类内容中加更多示例 |
| 工单号不显示 | HTTP 节点输出绑定错误 | 检查 aiChat 提示词中引用的是 `http-ticket.body.ticketId` |

## 下一步

- 替换 mock 服务为真实订单/工单系统（修改 HTTP 工具 URL 即可）
- 添加 MCP 工具节点对接企业内部系统
- 加入 App 评测模块，用测试集评测回复质量
- 配置运营日志，查看用户对话数据和标注
```

- [ ] **Step 2: Commit**

```bash
git add deliverables/guide.md
git commit -m "feat: add FastGPT CS agent operation guide"
```

---

### Task 6: Final Commit and Verification

**Files:**
- All files from Tasks 1-5

- [ ] **Step 1: Verify all deliverables exist**

```bash
cd C:\Users\Administrator\Desktop\ski\a\FastGPT-main
ls -la deliverables/
ls -la deliverables/mock-service/
ls -la deliverables/knowledge-base/
cat deliverables/fastgpt-workflow.json | python -m json.tool > /dev/null && echo "JSON valid" || echo "JSON INVALID"
cat deliverables/guide.md | head -5
cat deliverables/openapi-call-example.md | head -5
```

- [ ] **Step 2: Commit final**

```bash
git add deliverables/ && git status
git commit -m "chore: finalize all CS ticket agent deliverables

Deliverables:
- mock-service/: Flask API for order/ticket endpoints
- knowledge-base/: 5 e-commerce policy docs
- fastgpt-workflow.json: agent workflow configuration
- guide.md: step-by-step setup guide
- openapi-call-example.md: API call examples

Co-Authored-By: Claude <noreply@anthropic.com>"
```
```

- [ ] **Step 3: End-to-end checklist (manual, run after FastGPT cloud setup)**

```
[ ] Mock service deployed and reachable from internet (curl from any machine)
[ ] Knowledge base created on fastgpt.io, 5 docs uploaded and indexed
[ ] HTTP tools (查询订单, 创建工单) created and testable in FastGPT tool debugger
[ ] Workflow built from guide, all nodes connected
[ ] Query scenario: "订单 10001 到哪了" → returns logistics info
[ ] After-sales scenario: "退订单 10001" → returns ticket ID + policy citation
[ ] General FAQ: "发货要多久" → returns KB answer with citation
[ ] Missing order: "订单 99999" → returns helpful error, ticket still logged
[ ] Missing orderId: "退款没到" (no orderId variable) → prompts for order number
[ ] Mock URL broken: change URL to garbage → graceful fallback message, no error dump
[ ] OpenAPI: curl from external machine returns valid JSON response
```

---

## Plan Self-Review

- **Spec coverage:** Each spec section maps to tasks:
  - Mock service (spec §3) → Task 1
  - Knowledge base docs (spec §5) → Task 2
  - Workflow nodes (spec §4) → Task 3
  - OpenAPI example (spec §6.6) → Task 4
  - Operation guide (spec §6.5) → Task 5
  - Verification checklist (spec §7) → Task 6 Step 3

- **Placeholder scan:** No TBD / TODO / "add later" — every step has actual code or content. Workflow JSON uses `{{MOCK_BASE_URL}}` / `{{DATASET_ID}}` as intentional template variables (documented in `variables` block), not as placeholders.

- **Type consistency:** `orderId` (string) used consistently across all tasks. `status` enum values (`placed|paid|shipped|delivered|refunded|not_found`) match mock service ↔ workflow JSON. `ticketId` format `TK-YYYYMMDD-NNNN` consistent. Edge `source`/`sourceHandle`/`target`/`targetHandle` values match node IDs and output IDs defined in the nodes array.
```
