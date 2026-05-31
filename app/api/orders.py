"""orders — 订单 API（用户订单加载、缓存、直接查询）

用户登录时前端调用该接口加载订单，常驻内存。
提供直接查询能力，无需 LLM 介入。
"""
import json
from fastapi import APIRouter, Depends, HTTPException
from app.auth.jwt import require_auth
from app.tools._mock import MOCK_ORDERS, MOCK_USER_ORDERS
from app.cache.order_cache import order_cache

router = APIRouter(prefix="/orders", tags=["orders"])


def _get_orders_for_user(user_id: str) -> list[dict]:
    """获取用户订单列表，合并通用订单和用户专属订单"""
    all_orders = list(MOCK_ORDERS.values())
    for o in MOCK_USER_ORDERS.values():
        if o.get("user_id") == user_id or user_id in ("U-10086", "anonymous"):
            all_orders.append(o)
    return all_orders


@router.get("/list")
async def list_orders(payload: dict = Depends(require_auth)):
    """获取当前用户的订单列表，自动回填缓存"""
    user_id = payload.get("user_id", "anonymous")
    orders = _get_orders_for_user(user_id)
    # 异步回填缓存
    import asyncio
    asyncio.create_task(order_cache.set_many(orders))
    return {"orders": orders, "total": len(orders)}


@router.get("/{order_id}")
async def get_order(order_id: str, payload: dict = Depends(require_auth)):
    """获取单个订单详情"""
    user_id = payload.get("user_id", "anonymous")
    orders = _get_orders_for_user(user_id)
    for o in orders:
        if o["order_id"] == order_id:
            return o
    raise HTTPException(status_code=404, detail="订单不存在")
