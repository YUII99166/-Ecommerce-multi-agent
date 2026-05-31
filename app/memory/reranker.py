"""Re-ranker

Provider 选一:
  - local: 本地 CrossEncoder（maidalun1020/bce-reranker-base_v1，首次自动下载）
  - siliconflow: BAAI/bge-reranker-v2-m3 via API（推荐，免费额度）
  - dashscope: gte-rerank-hybrid via API

使用:
    # 默认本地
    reranker = Reranker()
    # 切到 SiliconFlow
    reranker = Reranker(mode="siliconflow", api_key="sk-xxx")
"""

from functools import lru_cache
from typing import Optional

from app.config import get_settings
from app.logger import log

settings = get_settings()
_LOCAL_MODEL = "maidalun1020/bce-reranker-base_v1"
_SILICONFLOW_URL = "https://api.siliconflow.cn/v1/rerank"
_SILICONFLOW_MODEL = "BAAI/bge-reranker-v2-m3"


class Reranker:
    """Re-ranker 封装，支持 local / siliconflow / dashscope"""

    def __init__(self, mode: str = "", api_key: Optional[str] = None):
        self._mode = mode or settings.reranker_provider or "local"
        self._model = None
        self._api_key = (
            api_key
            or settings.siliconflow_api_key
            or settings.dashscope_api_key
            or ""
        )
        # 加权 RRF 权重
        self._vector_weight = getattr(settings, "hybrid_vector_weight", 0.7)
        self._bm25_weight = getattr(settings, "hybrid_bm25_weight", 0.3)

    def rerank(
        self,
        query: str,
        documents: list[dict],
        top_k: int = 8,
    ) -> list[dict]:
        if not documents:
            return []

        if self._mode == "siliconflow" and self._api_key:
            return self._rerank_siliconflow(query, documents, top_k)
        if self._mode == "dashscope" and self._api_key:
            return self._rerank_dashscope(query, documents, top_k)

        return self._fallback(query, documents, top_k)

    def _fallback(self, query: str, documents: list[dict], top_k: int) -> list[dict]:
        """兜底：加权 RRF 分数融合

        vector 权重 0.7，BM25 权重 0.3。
        """
        bm25_docs = [d for d in documents if d.get("source") == "bm25"]
        vector_docs = [d for d in documents if d.get("source") == "vector"]

        bm25_sorted = sorted(bm25_docs, key=lambda x: x.get("score", 0), reverse=True)
        vector_sorted = sorted(vector_docs, key=lambda x: x.get("score", 0), reverse=True)

        K = 60
        rrf_scores: dict[str, dict] = {}
        for rank, doc in enumerate(bm25_sorted):
            rrf = self._bm25_weight / (K + rank + 1)
            did = doc["id"]
            if did not in rrf_scores:
                rrf_scores[did] = dict(doc)
                rrf_scores[did]["rerank_score"] = 0.0
            rrf_scores[did]["rerank_score"] += rrf

        for rank, doc in enumerate(vector_sorted):
            rrf = self._vector_weight / (K + rank + 1)
            did = doc["id"]
            if did not in rrf_scores:
                rrf_scores[did] = dict(doc)
                rrf_scores[did]["rerank_score"] = 0.0
            rrf_scores[did]["rerank_score"] += rrf

        results = sorted(rrf_scores.values(), key=lambda x: x["rerank_score"], reverse=True)
        for r in results:
            r["source"] = "rrf_fusion"
        return results[:top_k]

    # ─── 本地 ───

    def _rerank_local(self, query: str, documents: list[dict], top_k: int) -> list[dict]:
        if self._model is None:
            log.info("Loading local reranker: %s ...", _LOCAL_MODEL)
            from sentence_transformers import CrossEncoder
            self._model = CrossEncoder(_LOCAL_MODEL, device="cpu")
            log.info("Local reranker loaded")

        pairs = [[query, d["content"]] for d in documents]
        scores = self._model.predict(pairs, show_progress_bar=False)

        scored = list(zip(documents, scores))
        scored.sort(key=lambda x: x[1], reverse=True)

        results = []
        for doc, score in scored[:top_k]:
            d = dict(doc)
            d["rerank_score"] = float(score)
            d["source"] = d.get("source", "reranked")
            results.append(d)
        return results

    # ─── SiliconFlow ───

    def _rerank_siliconflow(self, query: str, documents: list[dict], top_k: int) -> list[dict]:
        import httpx

        texts = [d["content"] for d in documents]
        payload = {
            "model": _SILICONFLOW_MODEL,
            "query": query,
            "documents": texts,
            "top_n": top_k,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            resp = httpx.post(
                _SILICONFLOW_URL,
                json=payload,
                headers=headers,
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            log.warning("SiliconFlow reranker failed: %s, fallback to local", e)
            return self._rerank_local(query, documents, top_k)

        reranked = []
        for item in data.get("results", []):
            idx = item["index"]
            if idx < len(documents):
                doc = dict(documents[idx])
                doc["rerank_score"] = item["relevance_score"]
                doc["source"] = "reranked"
                reranked.append(doc)

        if reranked:
            return reranked[:top_k]
        log.warning("SiliconFlow returned empty, fallback to local")
        return self._rerank_local(query, documents, top_k)

    # ─── DashScope ───

    def _rerank_dashscope(self, query: str, documents: list[dict], top_k: int) -> list[dict]:
        from dashscope import TextReRank

        texts = [d["content"] for d in documents]
        try:
            response = TextReRank.call(
                model="gte-rerank",
                query=query,
                documents=texts,
                top_n=top_k,
                api_key=self._api_key,
            )
        except Exception as e:
            log.warning("DashScope reranker failed: %s, fallback to RRF", e)
            return self._fallback(query, documents, top_k)

        reranked = []
        if hasattr(response, "output") and response.output and response.output.results:
            for item in response.output.results:
                idx = item.index
                if idx < len(documents):
                    doc = dict(documents[idx])
                    doc["rerank_score"] = item.relevance_score
                    doc["source"] = doc.get("source", "reranked_cloud")
                    reranked.append(doc)

        if reranked:
            return reranked[:top_k]
        log.warning("DashScope returned empty, fallback to RRF")
        return self._fallback(query, documents, top_k)


@lru_cache()
def get_reranker() -> Reranker:
    return Reranker()
