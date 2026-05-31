"""shopping — 导购领域工具（通过 product_db 查 ChromaDB + Redis，兜底 mock）"""

import json
from langchain_core.tools import tool
from app.tools.product_db import search_products as db_search, get_product_by_id
from app.tools._mock import MOCK_PRODUCTS


@tool
def search_products(query: str, category: str = "", max_price: float = 0) -> str:
    """搜索商品"""
    try:
        results = db_search(query, category=category, max_price=max_price)
        # 过滤掉 metadata 中没有 product_id 的旧知识库文档
        products = []
        for r in results:
            meta = r.get("metadata", {})
            pid = meta.get("product_id", "")
            if not pid:
                continue
            pricing = r.get("pricing", {})
            products.append({
                "product_id": pid,
                "name": meta.get("product_name", ""),
                "brand": meta.get("brand", ""),
                "category": meta.get("category", ""),
                "price": pricing.get("current_price", 0),
                "description": r.get("content", "")[:100],
            })
        # ChromaDB 结果太少时补充 mock
        if len(products) < 3:
            for p in MOCK_PRODUCTS.values():
                if len(products) >= 8:
                    break
                pid = p["product_id"]
                if any(pp["product_id"] == pid for pp in products):
                    continue
                if category and p["category"] != category:
                    continue
                if max_price and p["price"] > max_price:
                    continue
                if query.lower() in p["name"].lower() or query.lower() in p["brand"].lower():
                    products.append({
                        "product_id": pid,
                        "name": p["name"],
                        "brand": p["brand"],
                        "category": p["category"],
                        "price": p["price"],
                        "description": p["description"],
                    })
        return json.dumps({"results": products, "total": len(products)}, ensure_ascii=False)
    except Exception:
        # 兜底 mock
        results = [p for p in MOCK_PRODUCTS.values()
                   if query.lower() in p["name"].lower()
                   or query.lower() in p["brand"].lower()
                   or query.lower() in p["category"].lower()]
        if category:
            results = [r for r in results if category in r["category"]]
        if max_price > 0:
            results = [r for r in results if r["price"] <= max_price]
        return json.dumps({"results": results, "total": len(results)}, ensure_ascii=False)


@tool
def product_detail(product_id: str) -> str:
    """获取商品详情"""
    try:
        product = get_product_by_id(product_id)
        if product:
            return json.dumps(product, ensure_ascii=False)
    except Exception:
        pass
    product = MOCK_PRODUCTS.get(product_id)
    if not product:
        return f"未找到商品 {product_id}"
    return json.dumps(product, ensure_ascii=False)


@tool
def compare_products(product_ids: str) -> str:
    """对比多个商品，product_ids 用逗号分隔"""
    ids = [pid.strip() for pid in product_ids.split(",")]
    products = []
    for pid in ids:
        try:
            p = get_product_by_id(pid)
            if p:
                products.append(p)
                continue
        except Exception:
            pass
        p = MOCK_PRODUCTS.get(pid)
        if p:
            products.append(p)
    if not products:
        return "没有找到可对比的商品"
    return json.dumps({"对比商品": products, "count": len(products)}, ensure_ascii=False)


@tool
def recommend_products(需求: str, budget: float = 0) -> str:
    """根据用户需求推荐商品"""
    results = list(MOCK_PRODUCTS.values())
    if budget > 0:
        results = [r for r in results if r["price"] <= budget]
    return json.dumps({"推荐": results[:3], "total": len(results)}, ensure_ascii=False)


@tool
def get_categories() -> str:
    """获取商品分类列表"""
    return json.dumps({
        "categories": [
            {"name": "手机", "count": 120},
            {"name": "笔记本", "count": 85},
            {"name": "耳机", "count": 200},
            {"name": "平板", "count": 45},
            {"name": "智能穿戴", "count": 150},
            {"name": "家电", "count": 300},
        ]
    }, ensure_ascii=False)
