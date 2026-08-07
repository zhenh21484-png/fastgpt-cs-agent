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
    "10005": {"status": "placed",    "logistics": None,                                       "refundStatus": None,           "amount": 199.00, "createdAt": "2026-08-07"},
    "10006": {"status": "paid",      "logistics": None,                                       "refundStatus": None,           "amount": 349.00, "createdAt": "2026-08-06"},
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

    return jsonify({"orderId": order_id, "errMsg": None, **row})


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
