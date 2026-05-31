"""RAG 知识库检索器

基于 ChromaDB 的语义搜索，管理 FAQ / 退换货政策 / 商品知识等全局知识库。
与用户记忆（画像 + 摘要）共用 ChromaDB 服务但隔离 Collection。

使用方式:
    from app.memory.rag import get_rag

    rag = get_rag()
    results = rag.search("退货政策是什么", top_k=3)
"""

from functools import lru_cache
from typing import Optional

from app.memory.chroma_client import get_chroma


class RAGRetriever:
    """知识库检索器

    提供知识文档的增删改查及语义检索能力。
    """

    def __init__(self):
        self._chroma = get_chroma()

    # ─── 文档管理 ───

    def add_document(
        self,
        doc_id: str,
        content: str,
        category: str = "faq",
        tags: Optional[list[str]] = None,
        title: str = "",
    ) -> str:
        """添加一条知识文档

        Args:
            doc_id: 唯一标识（如 "faq_return_policy"）
            content: 文档内容
            category: 分类（faq / policy / product / guide）
            tags: 标签列表
            title: 人类可读的标题，为空时使用 doc_id
        """
        return self._chroma.add_knowledge_doc(
            doc_id=doc_id,
            content=content,
            category=category,
            tags=tags,
            title=title,
        )

    def add_documents(self, docs: list[dict]) -> list[str]:
        """批量添加文档

        Args:
            docs: [{"doc_id": str, "content": str, "category": str, "tags": list}, ...]
        """
        ids = []
        for doc in docs:
            ids.append(self.add_document(**doc))
        return ids

    # ─── 检索 ───

    def search(
        self,
        query: str,
        top_k: int = 5,
        category: Optional[str] = None,
    ) -> list[dict]:
        """语义检索知识库

        Args:
            query: 搜索 query
            top_k: 返回 top-K 条
            category: 按分类过滤（可选）

        Returns:
            [{"id": str, "content": str, "metadata": dict, "score": float}, ...]
            按 score 升序（距离越小越相关）
        """
        return self._chroma.search_knowledge(
            query=query,
            top_k=top_k,
            category=category,
        )

    def search_with_context(
        self,
        query: str,
        top_k: int = 3,
        category: Optional[str] = None,
    ) -> str:
        """检索并格式化为上下文文本块，直接用于 LLM 置顶"""
        results = self.search(query=query, top_k=top_k, category=category)
        if not results:
            return ""

        lines = ["【相关知识】"]
        for i, r in enumerate(results, 1):
            cat = r["metadata"].get("category", "通用")
            lines.append(f"{i}. [{cat}] {r['content']}")
        return "\n".join(lines)

    # ─── 维护 ───

    def delete_document(self, doc_id: str):
        self._chroma.delete_knowledge_doc(doc_id)

    def count(self) -> int:
        return self._chroma.count_knowledge()


@lru_cache()
def get_rag() -> RAGRetriever:
    return RAGRetriever()
