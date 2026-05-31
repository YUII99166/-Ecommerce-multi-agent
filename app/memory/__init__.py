"""记忆系统 — 统一导出

三层记忆:
  L1 短期 — LangGraph AgentState.messages（当前请求内）
  L2 中期 — Redis（跨轮会话上下文 + 关键实体 + 消息滑动窗口）
  L3 长期 — ChromaDB（用户画像事实 + 对话摘要）

graph nodes 只调本模块导出的函数。
"""

from functools import lru_cache

from app.memory.chroma_client import ChromaClient, get_chroma
from app.memory.redis_client import RedisClient, get_redis
from app.memory.rag import RAGRetriever, get_rag
from app.memory.bm25_index import BM25Indexer, get_bm25, rebuild_bm25
from app.memory.reranker import Reranker, get_reranker
from app.memory.hybrid_search import HybridSearch, get_hybrid_search


@lru_cache(maxsize=1)
def _chroma():
    return get_chroma()


@lru_cache(maxsize=1)
def _redis():
    return get_redis()


# ─── L3 长期记忆: ChromaDB ───


import logging

_log = logging.getLogger(__name__)


def _redis_safe(method, *args, fallback=None, **kwargs):
    """调用 Redis 方法，连接失败时静默降级返回 fallback。"""
    try:
        return _redis().__getattribute__(method)(*args, **kwargs)
    except Exception as e:
        _log.warning("Redis %s 降级: %s", method, e)
        return fallback() if callable(fallback) else fallback


def save_fact(user_id: str, fact: str, category: str = "general", agent: str = "system"):
    _chroma().add_user_fact(user_id=user_id, fact=fact, category=category, agent=agent)
    _redis_safe("invalidate_profile_cache", user_id)


def load_profile(user_id: str) -> str:
    cached = _redis_safe("get_cached_profile", user_id)
    if cached:
        return cached
    profile = _chroma().get_user_profile(user_id=user_id, limit=20) or ""
    if profile:
        _redis_safe("cache_profile", user_id, profile)
    return profile


def save_summary(user_id: str, summary: str, round_start: int, round_end: int, session_id: str = ""):
    _chroma().add_conversation_summary(
        user_id=user_id, summary=summary,
        round_start=round_start, round_end=round_end, session_id=session_id,
    )
    # 写入新摘要后失效缓存，下次读取时重新加载
    _redis_safe("invalidate_summaries_cache", user_id)


def load_summaries(user_id: str) -> str:
    # 先查 Redis 缓存（L3 前置缓存，TTL 30 分钟）
    cached = _redis_safe("get_cached_summaries", user_id)
    if cached:
        return cached
    summaries = _chroma().get_conversation_summaries(user_id=user_id, limit=5) or ""
    if summaries:
        _redis_safe("cache_summaries", user_id, summaries)
    return summaries


# ─── L2 中期记忆: Redis ───


def save_session(session_id: str, user_id: str, context: dict | None = None, key_entities: dict | None = None):
    _redis_safe("save_session", session_id, user_id, context=context, key_entities=key_entities)


def get_session(session_id: str) -> dict:
    return _redis_safe("get_session", session_id, fallback={}) or {}


def update_session_context(session_id: str, updates: dict):
    _redis_safe("update_context", session_id, updates)


def update_key_entities(session_id: str, updates: dict):
    _redis_safe("update_entities", session_id, updates)


def push_message(session_id: str, role: str, content: str):
    _redis_safe("push_message", session_id, role, content)


def get_recent_messages(session_id: str) -> list[dict]:
    return _redis_safe("get_messages", session_id, fallback=[]) or []


# ─── 健康检查 ───


def check_storage_health() -> dict:
    chroma_ok = _chroma().ping()
    redis_ok = _redis().ping()
    return {
        "chromadb": {"status": "ok" if chroma_ok else "error"},
        "redis": {"status": "ok" if redis_ok else "error"},
    }


__all__ = [
    "save_fact", "load_profile",
    "save_summary", "load_summaries",
    "save_session", "get_session", "update_session_context", "update_key_entities",
    "push_message", "get_recent_messages",
    "check_storage_health",
    "get_chroma", "get_redis", "get_rag",
    "get_hybrid_search", "get_bm25", "get_reranker",
    "rebuild_bm25",
    "ChromaClient", "RedisClient", "RAGRetriever",
    "HybridSearch", "BM25Indexer", "Reranker",
]
