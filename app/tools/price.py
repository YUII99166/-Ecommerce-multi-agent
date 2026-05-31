"""price — 比价领域工具（通过 Redis + product_db，兜底 mock）"""

import json
from langchain_core.tools import tool
from app.tools.product_db import get_product_price
from app.tools._mock import MOCK_PRICES, MOCK_PROMOTIONS


@tool
def cross_platform_compare(product_id: str) -> str:
    """跨平台比价，返回各平台价格对比"""
    try:
        data = get_product_price(product_id)
        if data and "platforms" in data:
            # 新版 Redis 格式 → 转换为旧版兼容输出
            return json.dumps({
                "product_id": product_id,
                "name": data.get("product_name", ""),
                "平台价格": data["platforms"],
                "历史最低": data.get("history_low", 0),
                "最低日期": data.get("history_low_date", ""),
                "近30天趋势": data.get("trend_30d", ""),
            }, ensure_ascii=False)
    except Exception:
        pass
    data = MOCK_PRICES.get(product_id)
    if not data:
        return f"未找到商品 {product_id} 的比价信息"
    return json.dumps(data, ensure_ascii=False)


@tool
def promotion_query(keyword: str = "") -> str:
    """查询当前促销和优惠信息"""
    promotions = MOCK_PROMOTIONS
    if keyword:
        promotions = [p for p in promotions if keyword in p["name"] or keyword in p["desc"]]
    return json.dumps({"promotions": promotions, "total": len(promotions)}, ensure_ascii=False)


@tool
def price_trend(product_id: str) -> str:
    """查询商品价格趋势"""
    try:
        data = get_product_price(product_id)
        if data and "trend_data" in data:
            return json.dumps({
                "product_id": product_id,
                "trend": data["trend_data"],
            }, ensure_ascii=False)
    except Exception:
        pass
    # 兜底硬编码趋势
    trends = {
        "PD-1001": [
            {"date": "2026-04-01", "price": 9499},
            {"date": "2026-04-15", "price": 9299},
            {"date": "2026-05-01", "price": 8999},
            {"date": "2026-05-15", "price": 8999},
        ],
        "PD-1005": [
            {"date": "2026-04-01", "price": 6299},
            {"date": "2026-04-15", "price": 6199},
            {"date": "2026-05-01", "price": 5999},
            {"date": "2026-05-15", "price": 5899},
        ],
        "PD-1003": [
            {"date": "2026-04-01", "price": 9999},
            {"date": "2026-04-15", "price": 9799},
            {"date": "2026-05-01", "price": 9499},
            {"date": "2026-05-15", "price": 9499},
        ],
        "PD-2001": [
            {"date": "2026-04-01", "price": 8499},
            {"date": "2026-04-15", "price": 8299},
            {"date": "2026-05-01", "price": 7999},
            {"date": "2026-05-15", "price": 7999},
        ],
        "PD-2005": [
            {"date": "2026-04-01", "price": 2699},
            {"date": "2026-04-15", "price": 2599},
            {"date": "2026-05-01", "price": 2499},
            {"date": "2026-05-15", "price": 2399},
        ],
        "PD-3001": [
            {"date": "2026-04-01", "price": 5290},
            {"date": "2026-04-15", "price": 5190},
            {"date": "2026-05-01", "price": 4990},
            {"date": "2026-05-15", "price": 4890},
        ],
    }
    data = trends.get(product_id)
    if not data:
        return f"未找到商品 {product_id} 的价格趋势数据"
    return json.dumps({"product_id": product_id, "trend": data}, ensure_ascii=False)
