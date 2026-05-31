"""review — 评价领域工具"""

import json
from langchain_core.tools import tool
from app.tools._mock import MOCK_REVIEWS


@tool
def query_reviews(product_id: str, top_k: int = 5) -> str:
    """查询商品评价列表"""
    data = MOCK_REVIEWS.get(product_id)
    if not data:
        return f"未找到商品 {product_id} 的评价信息"
    result = {
        "product_id": data["product_id"],
        "name": data["name"],
        "rating": data["rating"],
        "total_reviews": data["total_reviews"],
        "好评率": data["好评率"],
        "recent_reviews": data["recent_reviews"][:top_k],
    }
    return json.dumps(result, ensure_ascii=False)


@tool
def sentiment_analysis(product_id: str) -> str:
    """商品评价情感分析，提取优缺点关键词"""
    data = MOCK_REVIEWS.get(product_id)
    if not data:
        return f"未找到商品 {product_id} 的评价信息"
    return json.dumps({
        "product_id": product_id,
        "name": data["name"],
        "好评关键词": data["好评关键词"],
        "差评关键词": data["差评关键词"],
    }, ensure_ascii=False)


@tool
def product_rating(product_id: str) -> str:
    """查询商品评分"""
    data = MOCK_REVIEWS.get(product_id)
    if not data:
        return f"未找到商品 {product_id} 的评价信息"
    return json.dumps({
        "product_id": product_id,
        "name": data["name"],
        "rating": data["rating"],
        "total_reviews": data["total_reviews"],
        "好评率": data["好评率"],
    }, ensure_ascii=False)
