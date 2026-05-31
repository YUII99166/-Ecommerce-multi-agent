"""product_db — 产品数据库访问层

整合 ChromaDB（产品规格/语义搜索）+ Redis（价格/ID 映射），
不可用时自动降级到 MOCK_PRODUCTS / MOCK_PRICES 兜底。
"""

from typing import Optional

from app.memory.chroma_client import get_chroma
from app.memory.hybrid_search import get_hybrid_search
from app.memory.redis_client import get_redis
from app.tools._mock import MOCK_PRODUCTS, MOCK_PRICES
from app.logger import log


def search_products(
    query: str,
    category: str = "",
    max_price: float = 0,
    top_k: int = 8,
) -> list[dict]:
    """混合检索商品知识库，支持分类和价格过滤。

    优先走 HybridSearch（BM25 + Vector + Reranker），
    兜底走 MOCK_PRODUCTS 关键词匹配。
    """
    try:
        results = get_hybrid_search().search(query, top_k=top_k, category="product")
    except Exception as e:
        log.warning("HybridSearch failed, falling back to mock: %s", e)
        results = []

    if results:
        # 用 ChromaDB metadata 中的 product_id 补充 Redis 价格
        redis = get_redis()
        enriched = []
        for r in results:
            pid = r.get("metadata", {}).get("product_id", "")
            price_data = redis.get_product_price(pid) if pid else {}
            enriched.append({**r, "pricing": price_data})
        return enriched

    return _mock_search(query, category, max_price)


def get_product_by_id(product_id: str) -> Optional[dict]:
    """按 product_id 获取完整商品信息。

    合并 ChromaDB 文档内容（规格描述）和 Redis 定价数据。
    兜底到 MOCK_PRODUCTS。
    """
    # 1) 查 ChromaDB
    chroma = get_chroma()
    try:
        docs = chroma.knowledge.get(where={"product_id": product_id})
    except Exception:
        docs = None

    if docs and docs["ids"]:
        product_info = {
            "product_id": product_id,
            "name": docs["metadatas"][0].get("product_name", ""),
            "brand": docs["metadatas"][0].get("brand", ""),
            "content": docs["documents"][0],
            "metadata": docs["metadatas"][0],
        }
    else:
        mock = MOCK_PRODUCTS.get(product_id)
        if not mock:
            return None
        product_info = dict(mock)

    # 2) 补充 Redis 价格
    redis = get_redis()
    price_data = redis.get_product_price(product_id)
    if price_data:
        product_info["pricing"] = price_data
    elif product_id in MOCK_PRICES:
        product_info["pricing"] = MOCK_PRICES[product_id]

    return product_info


def get_product_price(product_id: str) -> dict:
    """获取商品定价数据，优先 Redis，兜底 MOCK_PRICES。"""
    redis = get_redis()
    try:
        data = redis.get_product_price(product_id)
        if data:
            return data
    except Exception:
        pass
    return MOCK_PRICES.get(product_id, {})


def get_doc_id(product_id: str) -> Optional[str]:
    """获取 product_id 对应的 ChromaDB doc_id。

    优先 Redis 映射，兜底按命名规则构造。
    """
    redis = get_redis()
    try:
        doc_id = redis.get_product_doc_id(product_id)
        if doc_id:
            return doc_id
    except Exception:
        pass

    # 兜底：product_pd_{编号}
    parts = product_id.split("-", 1)
    if len(parts) == 2 and parts[1].isdigit():
        return f"product_pd_{parts[1].lower()}"
    return None


def product_id_from_doc(doc_id: str) -> Optional[str]:
    """从 ChromaDB doc_id 反解 product_id。"""
    prefix = "product_pd_"
    if doc_id.startswith(prefix):
        num = doc_id[len(prefix):]
        return f"PD-{num}"
    return None


def _mock_search(query: str, category: str = "", max_price: float = 0) -> list[dict]:
    """关键词匹配 MOCK_PRODUCTS，返回统一格式。"""
    q = query.lower()
    results = []
    for p in MOCK_PRODUCTS.values():
        if category and p["category"] != category:
            continue
        if max_price and p["price"] > max_price:
            continue
        if q in p["name"].lower() or q in p["brand"].lower() or q in p["description"].lower():
            pid = p["product_id"]
            num = pid.split("-", 1)[1].lower()
            mock_price = MOCK_PRICES.get(pid, {})
            results.append({
                "id": f"product_pd_{num}",
                "content": p["description"],
                "metadata": {
                    "product_id": pid,
                    "brand": p["brand"],
                    "product_name": p["name"],
                    "category": "product",
                },
                "score": 0.5,
                "source": "mock_fallback",
                "pricing": mock_price,
            })
    return results
