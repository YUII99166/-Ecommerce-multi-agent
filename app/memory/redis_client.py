"""Redis 客户端 — L2 中期记忆层

存储结构:
  session:{session_id}                          → Hash（扁平字段）
    ├── user_id: str
    ├── current_intent: str
    ├── current_agent: str
    ├── round_count: int
    ├── awaiting_clarification: bool
    ├── human_in_loop: bool
    ├── last_order_id: str
    ├── last_product_id: str
    ├── preferences: JSON                       # 任意 key-value（非每轮写入）
    ├── created_at: ISO timestamp
    └── updated_at: ISO timestamp
    TTL: 24h

  session:{session_id}:msgs                     → List（滑动窗口）
    最近 N 条消息，LPUSH + LTRIM 维护
    TTL: 24h（独立刷新）

  user:sessions:{user_id}                       → Set（用户→会话索引）
    TTL: 24h（独立刷新）

  product:price:{product_id}                    → Hash
    ├── current_price, history_low: number
    ├── history_low_date, trend_30d: str
    ├── platforms_json, trend_json: JSON        # _json 后缀字段自动反序列化

  product:doc_id:{product_id}                   → String

  profile:{user_id}                             → String（L3 缓存）
    TTL: 1h
"""

import json
import time
from datetime import datetime, timezone
from functools import lru_cache
from typing import Optional

import redis as redis_py

from app.config import get_settings

settings = get_settings()

# ── 连接池（模块级单例）──
_POOL = redis_py.ConnectionPool(
    host=settings.redis_host,
    port=settings.redis_port,
    db=settings.redis_db,
    password=settings.redis_password or None,
    decode_responses=True,
    socket_connect_timeout=2,
)

KEY_PREFIX = "session"
DEFAULT_TTL = 86400  # 24h
MESSAGE_TTL = 86400  # 24h
INDEX_TTL = 86400    # 24h
MAX_MESSAGES = 6     # 保留最近 3 轮（user + assistant = 2/轮）

# 无需 JSON 反序列化的普通 Hash 字段
_SESSION_SCALAR_FIELDS = {
    "user_id", "current_intent", "current_agent", "round_count",
    "awaiting_clarification", "human_in_loop",
    "last_order_id", "last_product_id",
    "created_at", "updated_at",
}


class RedisClient:
    def __init__(self):
        self._client = redis_py.Redis(connection_pool=_POOL)

    # ─── 连接 ───

    def ping(self) -> bool:
        try:
            return self._client.ping()
        except Exception:
            return False

    @staticmethod
    def _session_key(session_id: str) -> str:
        return f"{KEY_PREFIX}:{session_id}"

    @staticmethod
    def _messages_key(session_id: str) -> str:
        return f"{KEY_PREFIX}:{session_id}:msgs"

    @staticmethod
    def _user_index_key(user_id: str) -> str:
        return f"user:sessions:{user_id}"

    # ─── Session 上下文（扁平 Hash） ───

    def save_session(
        self,
        session_id: str,
        user_id: str,
        context: Optional[dict] = None,
        key_entities: Optional[dict] = None,
        ttl: int = DEFAULT_TTL,
    ):
        """保存/更新 session — context 展开为扁平 Hash 字段"""
        key = self._session_key(session_id)
        now = datetime.now(timezone.utc).isoformat()

        pipe = self._client.pipeline()
        pipe.hset(key, "user_id", user_id)
        pipe.hset(key, "created_at", now)
        pipe.hset(key, "updated_at", now)

        if context:
            for k, v in context.items():
                if isinstance(v, bool):
                    pipe.hset(key, k, "true" if v else "false")
                else:
                    pipe.hset(key, k, str(v) if v is not None else "")

        if key_entities:
            for k, v in key_entities.items():
                if isinstance(v, (dict, list)):
                    pipe.hset(key, k, json.dumps(v, ensure_ascii=False))
                else:
                    pipe.hset(key, k, str(v) if v is not None else "")

        pipe.expire(key, ttl)
        pipe.execute()

        # 更新用户索引
        self._add_user_session(user_id, session_id)

    def _add_user_session(self, user_id: str, session_id: str):
        """用户→会话 Set 添加"""
        idx_key = self._user_index_key(user_id)
        pipe = self._client.pipeline()
        pipe.sadd(idx_key, session_id)
        pipe.expire(idx_key, INDEX_TTL)
        pipe.execute()

    def get_session(self, session_id: str) -> dict:
        """获取 session — 返回扁平 dict"""
        key = self._session_key(session_id)
        data = self._client.hgetall(key)
        if not data:
            return {}

        # 兼容旧格式：曾用 context/key_entities 嵌套 JSON
        if "context" in data or "messages" in data:
            return self._migrate_old_session(data)

        result = {}
        for k, v in data.items():
            if k in _SESSION_SCALAR_FIELDS:
                result[k] = v
            else:
                # key_entities 中的复杂字段（preferences 等）
                try:
                    result[k] = json.loads(v)
                except (json.JSONDecodeError, TypeError):
                    result[k] = v
        return result

    @staticmethod
    def _migrate_old_session(data: dict) -> dict:
        """旧格式（context 嵌套 JSON）→ 扁平格式"""
        result = {"user_id": data.get("user_id", "")}
        ctx_raw = data.get("context", "{}")
        if isinstance(ctx_raw, str):
            try:
                ctx = json.loads(ctx_raw)
                result.update(ctx)
            except (json.JSONDecodeError, TypeError):
                pass
        entities_raw = data.get("key_entities", "{}")
        if isinstance(entities_raw, str):
            try:
                entities = json.loads(entities_raw)
                result.update(entities)
            except (json.JSONDecodeError, TypeError):
                pass
        return result

    def update_context(self, session_id: str, updates: dict):
        """增量更新 session 字段 — 直接 HSET"""
        key = self._session_key(session_id)
        if not self._client.exists(key):
            return
        pipe = self._client.pipeline()
        for k, v in updates.items():
            if isinstance(v, bool):
                pipe.hset(key, k, "true" if v else "false")
            elif isinstance(v, (dict, list)):
                pipe.hset(key, k, json.dumps(v, ensure_ascii=False))
            else:
                pipe.hset(key, k, str(v) if v is not None else "")
        pipe.hset(key, "updated_at", datetime.now(timezone.utc).isoformat())
        pipe.execute()

    def update_entities(self, session_id: str, updates: dict):
        """增量更新 key_entities — 语义同 update_context"""
        self.update_context(session_id, updates)

    # ─── 消息记录（Redis List 滑动窗口） ───

    def push_message(self, session_id: str, role: str, content: str):
        """追加一条消息到 List 头部，超出 MAX_MESSAGES 时修剪"""
        key = self._messages_key(session_id)
        msg = json.dumps({"role": role, "content": str(content)[:1000]}, ensure_ascii=False)
        pipe = self._client.pipeline()
        pipe.lpush(key, msg)
        pipe.ltrim(key, 0, MAX_MESSAGES - 1)
        pipe.expire(key, MESSAGE_TTL)
        pipe.execute()

    def get_messages(self, session_id: str) -> list[dict]:
        """获取最近消息（List 中 LRANGE 读出）"""
        key = self._messages_key(session_id)
        raw_list = self._client.lrange(key, 0, -1)
        result = []
        for item in raw_list:
            try:
                result.append(json.loads(item))
            except (json.JSONDecodeError, TypeError):
                continue
        # lpush 是逆序，反转成时间正序
        result.reverse()
        return result

    # ─── 用户会话索引 ───

    def list_user_sessions(self, user_id: str) -> list[str]:
        """列出用户所有活跃 session_id"""
        key = self._user_index_key(user_id)
        members = self._client.smembers(key)
        return list(members)

    # ─── 用户画像缓存（L3 前置缓存） ───

    def cache_profile(self, user_id: str, profile_text: str, ttl: int = 3600):
        self._client.setex(f"profile:{user_id}", ttl, profile_text)

    def get_cached_profile(self, user_id: str) -> Optional[str]:
        val = self._client.get(f"profile:{user_id}")
        return val if val else None

    def invalidate_profile_cache(self, user_id: str):
        self._client.delete(f"profile:{user_id}")

    # ─── 对话摘要缓存（L3 前置缓存，TTL 30 分钟） ───

    def cache_summaries(self, user_id: str, summaries_text: str, ttl: int = 1800):
        """缓存用户对话摘要"""
        self._client.setex(f"summaries:{user_id}", ttl, summaries_text)

    def get_cached_summaries(self, user_id: str) -> Optional[str]:
        val = self._client.get(f"summaries:{user_id}")
        return val if val else None

    def invalidate_summaries_cache(self, user_id: str):
        self._client.delete(f"summaries:{user_id}")

    # ─── 产品价格（Hash，_json 后缀自动反序列化） ───

    def set_product_price(self, product_id: str, price_data: dict):
        """存储商品定价数据（全量覆盖）"""
        key = f"product:price:{product_id}"
        mapping = {}
        for k, v in price_data.items():
            if isinstance(v, (dict, list)):
                mapping[f"{k}_json"] = json.dumps(v, ensure_ascii=False)
            else:
                mapping[k] = str(v)
        self._client.hset(key, mapping=mapping)

    def get_product_price(self, product_id: str) -> dict:
        """获取商品定价数据。

        - _json 后缀字段自动反序列化
        - 旧格式（无 _json 后缀但值为 JSON）兼容
        - 标量字段恢复为 int/float
        """
        key = f"product:price:{product_id}"
        raw = self._client.hgetall(key)
        if not raw:
            return {}
        result = {}
        for k, v in raw.items():
            if k.endswith("_json"):
                field_name = k[:-5]
                try:
                    result[field_name] = json.loads(v)
                except (json.JSONDecodeError, TypeError):
                    result[k] = v
            elif v and v[0] in ("[", "{"):
                # 旧格式兼容：未加 _json 后缀但存了 JSON string
                try:
                    result[k] = json.loads(v)
                except (json.JSONDecodeError, TypeError):
                    result[k] = v
            else:
                try:
                    result[k] = int(v) if "." not in v else float(v)
                except (ValueError, TypeError):
                    result[k] = v
        return result

    # ─── 产品 ID 映射 ───

    def set_product_doc_id(self, product_id: str, doc_id: str):
        self._client.set(f"product:doc_id:{product_id}", doc_id)

    def get_product_doc_id(self, product_id: str) -> Optional[str]:
        return self._client.get(f"product:doc_id:{product_id}")

    # ─── 生命周期 ───

    def delete_session(self, session_id: str):
        """删除 session + 关联消息 + 用户索引"""
        sess = self.get_session(session_id)
        user_id = sess.get("user_id", "")
        pipe = self._client.pipeline()
        pipe.delete(self._session_key(session_id))
        pipe.delete(self._messages_key(session_id))
        if user_id:
            pipe.srem(self._user_index_key(user_id), session_id)
        pipe.execute()

    def refresh_ttl(self, session_id: str, ttl: int = DEFAULT_TTL):
        """刷新 session TTL"""
        key = self._session_key(session_id)
        self._client.expire(key, ttl)

    def cleanup(self):
        """清空所有 session 和消息 key（测试用，SCAN 遍历）"""
        cursor = 0
        patterns = [f"{KEY_PREFIX}:*", "user:sessions:*"]
        keys_to_delete = []
        for pattern in patterns:
            cursor = 0
            while True:
                cursor, keys = self._client.scan(cursor=cursor, match=pattern, count=100)
                keys_to_delete.extend(keys)
                if cursor == 0:
                    break
        if keys_to_delete:
            self._client.delete(*keys_to_delete)


@lru_cache()
def get_redis() -> RedisClient:
    return RedisClient()
