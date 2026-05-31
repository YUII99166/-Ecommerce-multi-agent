"""customer — 客服领域工具"""

import json
from langchain_core.tools import tool
from app.tools._mock import MOCK_MEMBER, MOCK_COUPONS, MOCK_INVOICES, MOCK_USER_ADDRESSES


@tool
def member_info(user_id: str = "") -> str:
    """查询会员信息（等级、积分、成长值）"""
    return json.dumps(MOCK_MEMBER, ensure_ascii=False)


@tool
def coupon_query(user_id: str = "") -> str:
    """查询用户可用优惠券"""
    return json.dumps({"coupons": MOCK_COUPONS, "total": len(MOCK_COUPONS)}, ensure_ascii=False)


@tool
def invoice_query(order_id: str) -> str:
    """查询订单发票信息"""
    for inv in MOCK_INVOICES.values():
        if inv["order_id"] == order_id:
            return json.dumps(inv, ensure_ascii=False)
    return json.dumps({
        "order_id": order_id, "invoice_status": "未开具",
        "提示": "该订单尚未开具发票，可在订单完成后30天内补开",
    }, ensure_ascii=False)


@tool
def get_addresses(user_id: str = "") -> str:
    """查询用户收货地址列表"""
    return json.dumps({"addresses": MOCK_USER_ADDRESSES, "total": len(MOCK_USER_ADDRESSES)}, ensure_ascii=False)


@tool
def complaint_handle(complaint_id: str = "", description: str = "") -> str:
    """提交投诉"""
    return json.dumps({
        "result": "投诉已受理",
        "complaint_id": complaint_id or "COMP-" + str(hash(description))[-6:],
        "status": "处理中",
        "预计回复": "24小时内",
    }, ensure_ascii=False)


@tool
def transfer_human(reason: str = "") -> str:
    """转接人工客服"""
    return json.dumps({
        "result": "正在为您转接人工客服",
        "reason": reason or "用户要求转人工",
        "queue": "当前排队人数：2人",
        "预计等待": "约3-5分钟",
    }, ensure_ascii=False)
