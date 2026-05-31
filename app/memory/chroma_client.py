"""ChromaDB 客户端封装

管理两个 Collection:
  - ecommerce_memory: 用户画像事实 + 对话摘要（按 user_id 检索）
  - ecommerce_knowledge: FAQ / 政策 / 商品知识库（语义检索）

Embedding 使用云端 API（DeepSeek / OpenAI 兼容），通过 .env 配置。
"""

from functools import lru_cache
from typing import Optional

import chromadb
from chromadb import Collection
from chromadb.config import Settings
from langchain_openai import OpenAIEmbeddings
from chromadb.api.types import EmbeddingFunction, Documents, Embeddings

from app.config import get_settings

settings = get_settings()


class CloudEmbeddingFunction(EmbeddingFunction):
    """云端 Embedding 适配器，封装 langchain_openai"""

    def __init__(self):
        base_url = settings.embedding_base_url or settings.llm_base_url
        api_key = settings.embedding_api_key or settings.llm_api_key
        self._client = OpenAIEmbeddings(
            model=settings.embedding_model,
            api_key=api_key,
            base_url=base_url or None,
        )

    def __call__(self, input: Documents) -> Embeddings:
        return self._client.embed_documents(input)


class ChromaClient:
    """ChromaDB 客户端封装，管理连接和 Collection 操作

    使用 PersistentClient 本地模式，无需启动独立服务器。
    数据存储在 settings.chroma_persist_path 目录。
    """

    def __init__(self):
        persist_path = getattr(settings, "chroma_persist_path", "./chroma_data")
        self._ef = CloudEmbeddingFunction()
        self._client = chromadb.PersistentClient(
            path=persist_path,
            settings=Settings(anonymized_telemetry=False, allow_reset=True),
        )
        # 按用户检索的长期记忆库（画像 + 摘要）
        self.memory: Collection = self._client.get_or_create_collection(
            name=settings.chroma_collection,  # ecommerce_memory
            embedding_function=self._ef,
        )
        # 全局知识库（FAQ / 政策 / 商品知识）
        self.knowledge: Collection = self._client.get_or_create_collection(
            name="ecommerce_knowledge",
            embedding_function=self._ef,
        )

    # ─── 健康检查 ───

    def ping(self) -> bool:
        try:
            self._client.heartbeat()
            return True
        except Exception:
            return False

    # ─── 用户画像事实 ───

    def add_user_fact(
        self,
        user_id: str,
        fact: str,
        category: str = "general",
        agent: str = "system",
    ) -> str:
        """保存一条用户画像事实"""
        import uuid
        from datetime import datetime, timezone

        fact_id = f"{user_id}_fact_{uuid.uuid4().hex[:8]}"
        self.memory.add(
            documents=[fact],
            metadatas=[{
                "user_id": user_id,
                "type": "user_fact",
                "category": category,
                "agent": agent,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }],
            ids=[fact_id],
        )
        return fact_id

    def get_user_profile(self, user_id: str, limit: int = 20) -> str:
        """检索用户最近 limit 条画像事实，返回格式化文本"""
        results = self.memory.get(
            where={"$and": [{"user_id": user_id}, {"type": "user_fact"}]},
            limit=limit,
        )
        if not results or not results["documents"]:
            return ""

        facts = []
        for doc, meta in zip(results["documents"], results["metadatas"]):
            cat = meta.get("category", "general") if meta else "general"
            facts.append(f"[{cat}] {doc}")

        return "\n".join(facts)

    def delete_user_fact(self, fact_id: str):
        """删除指定的事实"""
        self.memory.delete(ids=[fact_id])

    # ─── 对话摘要 ───

    def add_conversation_summary(
        self,
        user_id: str,
        summary: str,
        round_start: int,
        round_end: int,
        session_id: str = "",
    ) -> str:
        """保存一段对话摘要"""
        import uuid
        from datetime import datetime, timezone

        summary_id = f"{user_id}_summary_{uuid.uuid4().hex[:8]}"
        self.memory.add(
            documents=[summary],
            metadatas=[{
                "user_id": user_id,
                "type": "conversation_summary",
                "round_start": round_start,
                "round_end": round_end,
                "session_id": session_id or "",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }],
            ids=[summary_id],
        )
        return summary_id

    def get_conversation_summaries(self, user_id: str, limit: int = 5) -> str:
        """检索用户最近 limit 条对话摘要，按时间排序返回文本"""
        results = self.memory.get(
            where={"$and": [{"user_id": user_id}, {"type": "conversation_summary"}]},
            limit=limit,
        )
        if not results or not results["documents"]:
            return ""

        # 按时间正序排列
        items = list(zip(results["documents"], results["metadatas"]))
        items.sort(key=lambda x: x[1].get("timestamp", "") if x[1] else "")

        lines = []
        for doc, meta in items:
            rs = meta.get("round_start", "?") if meta else "?"
            re = meta.get("round_end", "?") if meta else "?"
            lines.append(f"[第{rs}-{re}轮] {doc}")

        return "\n".join(lines)

    # ─── 知识库 ───

    def add_knowledge_doc(
        self,
        doc_id: str,
        content: str,
        category: str = "faq",
        tags: Optional[list[str]] = None,
        title: str = "",
    ) -> str:
        """添加一条知识库文档"""
        from datetime import datetime, timezone

        self.knowledge.add(
            documents=[content],
            metadatas=[{
                "category": category,
                "tags": ",".join(tags) if tags else "",
                "title": title or doc_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }],
            ids=[doc_id],
        )
        return doc_id

    def search_knowledge(
        self,
        query: str,
        top_k: int = 5,
        category: Optional[str] = None,
    ) -> list[dict]:
        """语义搜索知识库，支持按 category 过滤"""
        where = {"category": category} if category else None
        results = self.knowledge.query(
            query_texts=[query],
            n_results=top_k,
            where=where,
        )
        if not results or not results["documents"] or not results["documents"][0]:
            return []

        docs = []
        for i in range(len(results["documents"][0])):
            docs.append({
                "id": results["ids"][0][i] if results.get("ids") else "",
                "content": results["documents"][0][i],
                "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                "score": results["distances"][0][i] if results.get("distances") else 0,
            })
        return docs

    def delete_knowledge_doc(self, doc_id: str):
        """删除知识库文档"""
        self.knowledge.delete(ids=[doc_id])

    def count_knowledge(self) -> int:
        return self.knowledge.count()


@lru_cache()
def get_chroma() -> ChromaClient:
    return ChromaClient()
