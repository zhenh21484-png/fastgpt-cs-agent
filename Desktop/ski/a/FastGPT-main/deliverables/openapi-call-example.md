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
