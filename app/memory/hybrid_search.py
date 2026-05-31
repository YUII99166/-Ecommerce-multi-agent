"""混合检索（多路召回 + Re-ranker）

流程:
  Query ──> BM25 (top 30) ──┐
          ┌────┐             ├──> Merge ──> Reranker ──> Top 8
          └────┘             │
  Query ──> Vector (top 30) ─┘

BM25: jieba 分词 + rank_bm25
Vector: ChromaDB + ZhipuAI embedding
Reranker: DashScope gte-rerank-hybrid（无 key 时自动降级为 RRF 融合）
"""

from functools import lru_cache
from typing import Optional

from app.config import get_settings
from app.logger import log

settings = get_settings()


class HybridSearch:
    """混合检索入口"""

    def __init__(self):
        from app.memory.bm25_index import get_bm25
        from app.memory.chroma_client import get_chroma
        from app.memory.reranker import get_reranker

        self._bm25 = get_bm25()
        self._chroma = get_chroma()
        self._reranker = get_reranker()

    def search(
        self,
        query: str,
        top_k: int = 8,
        bm25_k: int = 30,
        vector_k: int = 30,
        category: Optional[str] = None,
        min_score: Optional[float] = None,
    ) -> list[dict]:
        """混合检索主入口

        Args:
            query: 用户查询
            top_k: 最终返回数
            bm25_k: BM25 召回数
            vector_k: 向量召回数
            category: 按分类过滤（仅向量检索生效）
            min_score: 置信度阈值，低于此分数的结果剔除（仅对 API reranker 有效）

        Returns:
            [{"id", "content", "metadata", "score", "source", "rerank_score"}, ...]
        """
        # 1) BM25 召回
        bm25_results = self._bm25.search(query, top_k=bm25_k)
        log.debug("Hybrid BM25: %d results", len(bm25_results))

        # 2) 向量召回
        vector_results = self._chroma.search_knowledge(query, top_k=vector_k, category=category)
        # 统一字段名
        for r in vector_results:
            r["source"] = "vector"
        log.debug("Hybrid Vector: %d results", len(vector_results))

        # 3) 合并去重（按 id 去重，BM25 优先保留）
        seen: set[str] = set()
        merged = []
        for doc in bm25_results + vector_results:
            if doc["id"] not in seen:
                seen.add(doc["id"])
                merged.append(doc)

        log.debug("Hybrid merged: %d candidates", len(merged))

        # 4) Re-ranker
        reranked = self._reranker.rerank(query, merged, top_k=top_k)

        # 5) 标注是否可引用（仅 API reranker 有绝对置信度，RRF 融合全部可引用）
        from app.config import get_settings
        _settings = get_settings()
        threshold = min_score if min_score is not None else getattr(_settings, "rerank_min_score", 0.3)
        for r in reranked:
            if r.get("source") in ("reranked", "reranked_cloud") and r.get("rerank_score", 1) < threshold:
                r["citable"] = False
            else:
                r["citable"] = True

        log.info("Hybrid search: query=%s, candidates=%d, final=%d",
                 query[:50], len(merged), len(reranked))
        return reranked


@lru_cache()
def get_hybrid_search() -> HybridSearch:
    return HybridSearch()
