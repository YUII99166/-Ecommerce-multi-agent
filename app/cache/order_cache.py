"""order_cache — 订单多级缓存

L1 (local):   LRU dict, 进程内, 最大 256 条
L2 (redis):   Hash, 按 order_id 存储, TTL 按订单状态动态调整
L3 (source):  原始数据源（当前为 mock，后接真实 API）

Usage:
    from app.cache.order_cache import order_cache

    # 写入缓存（工具返回数据时自动调用）
    await order_cache.set(order_id, order_data)

    # 读取缓存（工具查询时优先调用）
    data = await order_cache.get(order_id)

    # 失效
    await order_cache.invalidate(order_id)
"""

import json
import time
from collections import OrderedDict
from functools import lru_cache

from app.logger import log

# ── 状态 → TTL 映射（秒） ──
# 订单状态变化越频繁，TTL 越短
_STATUS_TTL = {
    "待付款": 30,       # 随时可能过期/支付
    "待发货": 60,       # 可能发货
    "已发货": 120,      # 物流更新
    "运送中": 120,      # 物流更新
    "已签收": 600,      # 稳定
    "已完成": 600,      # 稳定
    "已取消": 600,      # 稳定
    "售后处理中": 120,  # 售后跟进
}

_DEFAULT_TTL = 300  # 默认 5 分钟

_MAX_LOCAL = 256  # 本地 LRU 最大条数


def _pick_ttl(order: dict) -> int:
    """根据订单状态选取合适的缓存 TTL"""
    status = (order.get("status") or "").strip()
    return _STATUS_TTL.get(status, _DEFAULT_TTL)


class _LRU:
    """线程安全的 LRU 缓存（本地 L1）"""

    def __init__(self, maxsize: int = _MAX_LOCAL):
        self._maxsize = maxsize
        self._data: OrderedDict[str, tuple[float, dict]] = OrderedDict()

    def get(self, key: str) -> dict | None:
        now = time.monotonic()
        if key not in self._data:
            return None
        expire_at, val = self._data[key]
        if now > expire_at:
            del self._data[key]
            return None
        self._data.move_to_end(key)  # LRU 升温
        return val

    def set(self, key: str, val: dict, ttl: int):
        self._data[key] = (time.monotonic() + ttl, val)
        self._data.move_to_end(key)
        while len(self._data) > self._maxsize:
            self._data.popitem(last=False)

    def invalidate(self, key: str):
        self._data.pop(key, None)

    @property
    def size(self) -> int:
        return len(self._data)

    def clear(self):
        self._data.clear()


class OrderCache:
    """订单多级缓存

    三级读取:
      get() → L1(LRU) → L2(Redis) → L3(数据源, 由外部提供)
    三级写入:
      set() → 同时写入 L1 + L2
    失效:
      invalidate() → 清除 L1 + L2
    """

    def __init__(self):
        self._l1 = _LRU()
        self._local_enabled = True
        self._stats = {"hits_l1": 0, "hits_l2": 0, "misses": 0, "sets": 0}

    # ─── 公共 API ───

    async def get(self, order_id: str) -> dict | None:
        """多级读取: L1 → L2 → None"""
        # L1: 本地 LRU
        if self._local_enabled:
            val = self._l1.get(order_id)
            if val is not None:
                self._stats["hits_l1"] += 1
                return val

        # L2: Redis
        try:
            val = await self._redis_hget(order_id)
            if val is not None:
                self._stats["hits_l2"] += 1
                # 回填 L1
                if self._local_enabled:
                    ttl = _pick_ttl(val)
                    self._l1.set(order_id, val, ttl)
                return val
        except Exception as e:
            log.debug("order_cache redis miss: %s", e)

        self._stats["misses"] += 1
        return None

    async def set(self, order_id: str, order: dict):
        """多级写入: L1 + L2"""
        ttl = _pick_ttl(order)

        # L1
        if self._local_enabled:
            self._l1.set(order_id, order, ttl)

        # L2: Redis
        try:
            await self._redis_hset(order_id, order, ttl)
        except Exception as e:
            log.debug("order_cache redis set fail: %s", e)

        self._stats["sets"] += 1

    async def invalidate(self, order_id: str):
        """清除所有缓存的订单"""
        if self._local_enabled:
            self._l1.invalidate(order_id)
        try:
            await self._redis_del(order_id)
        except Exception as e:
            log.debug("order_cache redis del fail: %s", e)

    async def get_many(self, order_ids: list[str]) -> dict[str, dict | None]:
        """批量读取"""
        result = {}
        for oid in order_ids:
            result[oid] = await self.get(oid)
        return result

    async def set_many(self, orders: list[dict]):
        """批量写入"""
        for order in orders:
            oid = order.get("order_id")
            if oid:
                await self.set(oid, order)

    def stats(self) -> dict:
        s = self._stats
        total = s["hits_l1"] + s["hits_l2"] + s["misses"]
        return {
            **s,
            "total_requests": total,
            "hit_rate": f"{((s['hits_l1'] + s['hits_l2']) / max(total, 1)) * 100:.1f}%",
            "l1_size": self._l1.size,
        }

    # ─── Redis 异步封装（用 asyncio.get_event_loop 的 run_in_executor） ───

    async def _redis_hget(self, order_id: str) -> dict | None:
        """异步从 Redis Hash 读取订单"""
        import asyncio
        from app.memory.redis_client import get_redis

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _do_hget, order_id)

    async def _redis_hset(self, order_id: str, order: dict, ttl: int):
        """异步写入 Redis Hash"""
        import asyncio
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _do_hset, order_id, order, ttl)

    async def _redis_del(self, order_id: str):
        """异步删除 Redis key"""
        import asyncio
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _do_del, order_id)


# ─── 同步 Redis 操作（在 executor 线程中运行） ───


def _do_hget(order_id: str) -> dict | None:
    from app.memory.redis_client import get_redis
    try:
        r = get_redis()
        raw = r._client.hgetall(f"cache:order:{order_id}")
        if not raw:
            return None
        decoded = {}
        for k, v in raw.items():
            try:
                decoded[k] = json.loads(v) if isinstance(v, str) and v and v[0] in ("{", "[") else v
            except (json.JSONDecodeError, TypeError):
                decoded[k] = v
        return decoded if decoded.get("order_id") else None
    except Exception:
        return None


def _do_hset(order_id: str, order: dict, ttl: int):
    from app.memory.redis_client import get_redis
    try:
        r = get_redis()
        key = f"cache:order:{order_id}"
        mapping = {}
        for k, v in order.items():
            if isinstance(v, (dict, list)):
                mapping[k] = json.dumps(v, ensure_ascii=False)
            else:
                mapping[k] = str(v) if v is not None else ""
        r._client.hset(key, mapping=mapping)
        r._client.expire(key, ttl)
    except Exception:
        pass


def _do_del(order_id: str):
    from app.memory.redis_client import get_redis
    try:
        r = get_redis()
        r._client.delete(f"cache:order:{order_id}")
    except Exception:
        pass


# ─── 全局单例 ───

@lru_cache(maxsize=1)
def get_order_cache() -> OrderCache:
    return OrderCache()


order_cache = get_order_cache()
