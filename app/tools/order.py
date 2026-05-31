"""order — 订单领域工具（带多级缓存）"""

import json
from langchain_core.tools import tool

from app.tools._mock import MOCK_ORDERS, MOCK_USER_ORDERS
from app.cache.order_cache import order_cache


def _get_order_from_source(order_id: str) -> dict | None:
    """原始数据源查询（当前为 mock，后接真实 API）"""
    return MOCK_ORDERS.get(order_id) or MOCK_USER_ORDERS.get(order_id)


async def _get_order(order_id: str) -> dict | None:
    """多级缓存查询: cache → 数据源"""
    # L1+L2: 检查缓存
    cached = await order_cache.get(order_id)
    if cached is not None:
        return cached

    # L3: 原始数据源
    order = _get_order_from_source(order_id)
    if order is not None:
        # 自动回填缓存
        await order_cache.set(order_id, order)

    return order


async def _list_orders() -> list[dict]:
    """列出所有订单并批量缓存"""
    orders = list(MOCK_ORDERS.values()) + list(MOCK_USER_ORDERS.values())
    # 批量缓存
    await order_cache.set_many(orders)
    return orders


@tool
async def query_order(order_id: str) -> str:
    """查询订单状态和物流信息"""
    order = await _get_order(order_id)
    if not order:
        return f"未找到订单 {order_id}"
    return json.dumps(order, ensure_ascii=False)


@tool
async def modify_address(order_id: str, new_address: str) -> str:
    """修改订单收货地址"""
    order = await _get_order(order_id)
    if not order:
        return f"未找到订单 {order_id}"
    if order["status"] in ("已发货", "已完成", "已取消"):
        return f"订单 {order_id} 当前状态为「{order['status']}」，无法修改地址"
    await order_cache.invalidate(order_id)
    return f"订单 {order_id} 收货地址已修改为「{new_address}」"


@tool
async def modify_note(order_id: str, note: str) -> str:
    """修改订单备注（如放丰巢、送货上门等）"""
    order = await _get_order(order_id)
    if not order:
        return f"未找到订单 {order_id}"
    await order_cache.invalidate(order_id)
    return f"订单 {order_id} 备注已更新为「{note}」"


@tool
async def expedite_shipping(order_id: str) -> str:
    """催发货"""
    order = await _get_order(order_id)
    if not order:
        return f"未找到订单 {order_id}"
    if order["status"] not in ("待发货",):
        return f"订单 {order_id} 状态为「{order['status']}」，无需催发货"
    return f"已为您催发货，订单 {order_id}，我们会尽快安排发出"


@tool
async def cancel_order(order_id: str, reason: str = "") -> str:
    """取消订单"""
    order = await _get_order(order_id)
    if not order:
        return f"未找到订单 {order_id}"
    if order["status"] in ("已发货", "已完成", "已取消"):
        return f"订单 {order_id} 当前状态为「{order['status']}」，无法取消"
    await order_cache.invalidate(order_id)
    return f"订单 {order_id} 已取消。原因：{reason or '用户主动取消'}"


@tool
async def confirm_receipt(order_id: str) -> str:
    """确认收货"""
    order = await _get_order(order_id)
    if not order:
        return f"未找到订单 {order_id}"
    if order["status"] != "已发货":
        return f"订单 {order_id} 状态为「{order['status']}」，无法确认收货"
    await order_cache.invalidate(order_id)
    return f"订单 {order_id} 已确认收货，感谢您的购买！"


@tool
async def extend_receipt(order_id: str, days: int = 3) -> str:
    """延长收货时间"""
    order = await _get_order(order_id)
    if not order:
        return f"未找到订单 {order_id}"
    if order["status"] != "已发货":
        return f"订单 {order_id} 状态为「{order['status']}」，无法延长收货"
    return f"订单 {order_id} 已延长 {days} 天收货时间"


@tool
async def list_recent_orders(user_id: str = "", days: int = 30) -> str:
    """查询最近订单列表（最近N天的订单）"""
    all_orders = list(MOCK_ORDERS.values())
    all_orders.extend(MOCK_USER_ORDERS.values())
    if user_id:
        all_orders = [o for o in all_orders if o.get("user_id") == user_id or "user_id" not in o]
    # 批量缓存到 L1
    await order_cache.set_many(all_orders)
    return json.dumps(all_orders, ensure_ascii=False)
