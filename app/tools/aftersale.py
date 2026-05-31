"""aftersale — 售后领域工具"""

import json
from langchain_core.tools import tool
from app.tools._mock import MOCK_ORDERS, MOCK_USER_ORDERS, MOCK_AFTERSALE_RECORDS


def _get_order(order_id: str) -> dict | None:
    return MOCK_ORDERS.get(order_id) or MOCK_USER_ORDERS.get(order_id)


@tool
def apply_return(order_id: str, reason: str) -> str:
    """申请退货"""
    order = _get_order(order_id)
    if not order:
        return f"未找到订单 {order_id}"
    if order["status"] not in ("已完成", "已发货", "已签收"):
        return f"订单 {order_id} 状态为「{order['status']}」，不符合退货条件"
    return json.dumps({
        "result": "退货申请已提交",
        "order_id": order_id,
        "reason": reason,
        "status": "审核中",
        "预计处理": "1-2个工作日",
    }, ensure_ascii=False)


@tool
def apply_exchange(order_id: str, reason: str) -> str:
    """申请换货"""
    order = _get_order(order_id)
    if not order:
        return f"未找到订单 {order_id}"
    if order["status"] not in ("已完成", "已发货", "已签收"):
        return f"订单 {order_id} 状态为「{order['status']}」，不符合换货条件"
    return json.dumps({
        "result": "换货申请已提交",
        "order_id": order_id,
        "reason": reason,
        "status": "审核中",
        "预计处理": "2-3个工作日",
    }, ensure_ascii=False)


@tool
def refund_status(order_id: str) -> str:
    """查询退款进度"""
    for record in MOCK_AFTERSALE_RECORDS.values():
        if record["order_id"] == order_id:
            return json.dumps(record, ensure_ascii=False)
    return json.dumps({
        "order_id": order_id, "status": "未找到售后记录",
        "提示": "该订单暂无退款/售后申请记录",
    }, ensure_ascii=False)


@tool
def price_protection(order_id: str) -> str:
    """申请价保（退差价）"""
    order = _get_order(order_id)
    if not order:
        return f"未找到订单 {order_id}"
    return json.dumps({
        "result": "价保申请已提交",
        "order_id": order_id,
        "退差价金额": "¥200.00",
        "预计到账": "1-3个工作日",
    }, ensure_ascii=False)


@tool
def resend_items(order_id: str, missing_items: str = "") -> str:
    """申请补发（少件/漏发）"""
    return json.dumps({
        "result": "补发申请已提交",
        "order_id": order_id,
        "missing_items": missing_items or "待确认",
        "预计发出": "1-2个工作日",
    }, ensure_ascii=False)


@tool
def return_policy(category: str = "") -> str:
    """查询退货/换货/退款政策"""
    policy = (
        "【7天无理由退货】商品保持完好，不影响二次销售，签收后7天内可申请。\n"
        "【15天换货】质量问题15天内可申请换货。\n"
        "【不支持退货商品】内衣裤、食品、化妆品（已拆封）、定制商品等。\n"
        "【退款时效】审核通过后1-7个工作日原路返回。"
    )
    return policy
