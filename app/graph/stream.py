"""stream — 单请求粒度的 Token 流队列 + Trace 事件推送

用法:
  from app.graph.stream import set_queue, get_queue, push_trace

  # SSE 端点: 创建队列并设置
  queue = asyncio.Queue()
  set_queue(queue)

  # Agent 节点: 获取队列并推送 token
  q = get_queue()
  if q:
      await q.put(("token", "你好"))

  # 推送 trace 事件
  push_trace({"type": "intent", ...})
"""

import asyncio
from contextvars import ContextVar
from typing import Any

_queue: ContextVar[asyncio.Queue[tuple[str, Any]] | None] = ContextVar(
    "stream_queue", default=None
)


def set_queue(q: asyncio.Queue[tuple[str, Any]] | None) -> None:
    _queue.set(q)


def get_queue() -> asyncio.Queue[tuple[str, Any]] | None:
    return _queue.get()


def push_trace(event: dict) -> None:
    """向 SSE 队列推送一条 trace 事件（非阻塞）"""
    q = get_queue()
    if q is not None:
        try:
            q.put_nowait(("trace", event))
        except asyncio.QueueFull:
            pass


def push_token(token: str) -> None:
    """向 SSE 队列推送一个 token"""
    q = get_queue()
    if q is not None:
        try:
            q.put_nowait(("token", token))
        except asyncio.QueueFull:
            pass
