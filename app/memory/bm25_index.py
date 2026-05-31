"""BM25 倒排索引

基于 jieba 分词 + rank_bm25，构建关键词检索索引。
索引持久化到磁盘，知识库更新后需要重建。
"""

import pickle
from pathlib import Path
from typing import Optional

import jieba
from rank_bm25 import BM25Okapi

from app.memory.chroma_client import get_chroma
from app.logger import log


INDEX_DIR = Path(__file__).parent.parent.parent / "data" / "bm25_index"


def _tokenize(text: str) -> list[str]:
    """jieba 中文分词"""
    return list(jieba.cut_for_search(text))


class BM25Indexer:
    """BM25 索引管理器"""

    def __init__(self):
        self.index: Optional[BM25Okapi] = None
        self.doc_ids: list[str] = []
        self.doc_texts: list[str] = []
        self.doc_metadatas: list[dict] = []

    # ─── 构建 ───

    def build(self) -> "BM25Indexer":
        """从 ChromaDB knowledge collection 加载全部文档，构建 BM25 索引"""
        chroma = get_chroma()
        all_docs = chroma.knowledge.get(limit=9999)

        self.doc_ids = all_docs["ids"]
        self.doc_texts = all_docs["documents"]
        self.doc_metadatas = all_docs["metadatas"]

        tokenized_corpus = [_tokenize(doc) for doc in self.doc_texts]
        self.index = BM25Okapi(tokenized_corpus)

        log.info("BM25 index built: %d docs", len(self.doc_ids))
        return self

    # ─── 持久化 ───

    def save(self):
        """保存索引到磁盘"""
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        # BM25Okapi 对象不可直接 pickle，存 tokenized 语料重建
        tokenized = [_tokenize(doc) for doc in self.doc_texts]
        data = {
            "doc_ids": self.doc_ids,
            "doc_texts": self.doc_texts,
            "doc_metadatas": self.doc_metadatas,
            "tokenized_corpus": tokenized,
        }
        path = INDEX_DIR / "bm25_index.pkl"
        with open(path, "wb") as f:
            pickle.dump(data, f)
        log.info("BM25 index saved: %s", path)

    def load(self) -> bool:
        """从磁盘加载索引，成功返回 True"""
        path = INDEX_DIR / "bm25_index.pkl"
        if not path.exists():
            return False
        with open(path, "rb") as f:
            data = pickle.load(f)

        self.doc_ids = data["doc_ids"]
        self.doc_texts = data["doc_texts"]
        self.doc_metadatas = data["doc_metadatas"]
        self.index = BM25Okapi(data["tokenized_corpus"])
        log.info("BM25 index loaded: %d docs", len(self.doc_ids))
        return True

    # ─── 检索 ───

    def search(self, query: str, top_k: int = 30) -> list[dict]:
        """BM25 检索，返回 [{"id": str, "content": str, "metadata": dict, "score": float}, ...]"""
        if not self.index:
            raise RuntimeError("BM25 index not built. call build() or load() first")

        query_tokens = _tokenize(query)
        scores = self.index.get_scores(query_tokens)

        # 按 score 降序排列，取 top_k
        scored = [
            (i, float(scores[i]))
            for i in range(len(scores))
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        top = scored[:top_k]

        results = []
        for idx, score in top:
            results.append({
                "id": self.doc_ids[idx],
                "content": self.doc_texts[idx],
                "metadata": self.doc_metadatas[idx] if idx < len(self.doc_metadatas) else {},
                "score": score,
                "source": "bm25",
            })
        return results


# ─── 全局单例 ───

_indexer: BM25Indexer | None = None


def get_bm25() -> BM25Indexer:
    """获取 BM25 索引（懒加载）"""
    global _indexer
    if _indexer is None:
        _indexer = BM25Indexer()
        if not _indexer.load():
            _indexer.build()
            _indexer.save()
    return _indexer


def rebuild_bm25():
    """强制重建索引（知识库更新后调用）"""
    global _indexer
    _indexer = BM25Indexer()
    _indexer.build()
    _indexer.save()
    return _indexer
