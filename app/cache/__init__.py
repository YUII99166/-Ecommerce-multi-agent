"""cache — 多级缓存层

架构:
  L1: 本地 LRU 字典（进程内，微秒级）
  L2: Redis（跨进程共享，毫秒级）
  L3: 原始数据源（外部 API / DB）

使用 ThreadPoolExecutor + asyncio 封装 Redis 调用，避免阻塞主线程。
"""
