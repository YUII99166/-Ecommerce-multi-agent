"""trace — 全流程白盒追踪系统

记录 Agent 执行的每个环节：意图识别、路由决策、LLM 推理、
工具调用（入参/出参）、节点流转、校验结果、记忆操作。

每条 trace 包含：
  - ts:     ISO 时间戳
  - type:   事件类型（见 TRACE_EVENTS）
  - seq:    请求内序号
  - data:   事件详情（dict）

所有 trace 通过 SSE 实时推送到前端，同时内存保留最近 N 条。
"""

import time
import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any
from contextvars import ContextVar


# ─── 事件类型常量 ───

TRACE_REQUEST_START = "request_start"       # 请求开始
TRACE_MEMORY_READ = "memory_read"           # 记忆读取（L2/L3）
TRACE_INTENT = "intent"                     # 意图识别结果
TRACE_ROUTE = "route"                       # 路由决策
TRACE_AGENT_START = "agent_start"           # Agent 开始执行
TRACE_LLM_THINKING = "llm_thinking"         # LLM 推理过程
TRACE_TOOL_CALL = "tool_call"               # 工具调用（含入参）
TRACE_TOOL_RESULT = "tool_result"           # 工具返回（含出参）
TRACE_AGENT_OUTPUT = "agent_output"         # Agent 生成回答
TRACE_AGENT_DONE = "agent_done"             # Agent 执行完毕
TRACE_ESCALATION = "escalation"             # 升级检测
TRACE_VALIDATION = "validation"             # 输出校验
TRACE_MEMORY_WRITE = "memory_write"         # 记忆写入
TRACE_NODE_COMPLETE = "node_complete"       # 节点完成
TRACE_ERROR = "error"                       # 错误
TRACE_REQUEST_DONE = "request_done"         # 请求完成


@dataclass
class TraceEvent:
    ts: str                # ISO 时间戳
    type: str              # 事件类型
    seq: int               # 序号
    data: dict             # 事件数据
    duration_ms: float = 0.0  # 耗时（可选）


class TraceLogger:
    """请求级别的追踪器"""

    def __init__(self):
        self.trace_id: str = uuid.uuid4().hex[:16]
        self._events: list[TraceEvent] = []
        self._seq = 0
        self._start = time.time()
        self._agent_starts: dict[str, float] = {}
        self._session_id: str = ""
        self._user_id: str = ""
        self._message: str = ""

    # ─── 记录方法 ───

    def _log(self, event_type: str, data: dict, duration_ms: float = 0.0) -> TraceEvent:
        self._seq += 1
        ev = TraceEvent(
            ts=datetime.now(timezone.utc).isoformat(),
            type=event_type,
            seq=self._seq,
            data=data,
            duration_ms=duration_ms,
        )
        self._events.append(ev)
        # 实时推送到 SSE 队列（运行时导入避免循环依赖）
        try:
            from app.graph.stream import push_trace
            push_trace(asdict(ev))
        except Exception:
            pass
        return ev

    def request_start(self, user_msg: str, session_id: str, user_id: str):
        self._session_id = session_id
        self._user_id = user_id
        self._message = user_msg[:200]
        self._log(TRACE_REQUEST_START, {
            "trace_id": self.trace_id,
            "message": user_msg[:200],
            "session_id": session_id,
            "user_id": user_id,
        })

    def memory_read(self, layer: str, source: str, summary: str, details: dict | None = None):
        self._log(TRACE_MEMORY_READ, {
            "layer": layer,       # "L2" / "L3"
            "source": source,     # "redis" / "chromadb"
            "summary": summary,
            "details": details or {},
        })

    def intent(self, raw_query: str, rewritten: str,
               l1: str, l2: str, confidence: float, agent: str, path_level: str):
        self._log(TRACE_INTENT, {
            "raw_query": raw_query,
            "rewritten_query": rewritten,
            "l1_intent": l1,
            "l2_intent": l2,
            "confidence": round(confidence, 3),
            "routed_agent": agent,
            "path_level": path_level,
        })

    def route(self, source_node: str, target_node: str, reason: str = ""):
        self._log(TRACE_ROUTE, {
            "from": source_node,
            "to": target_node,
            "reason": reason,
        })

    def agent_start(self, name: str):
        t = time.time()
        self._agent_starts[name] = t
        self._log(TRACE_AGENT_START, {
            "agent": name,
        })

    def llm_thinking(self, agent: str, thought: str, stage: str = "reasoning"):
        self._log(TRACE_LLM_THINKING, {
            "agent": agent,
            "stage": stage,
            "thought": thought[:500],
        })

    def tool_call(self, agent: str, tool_name: str, params: dict):
        self._log(TRACE_TOOL_CALL, {
            "agent": agent,
            "tool": tool_name,
            "params": self._truncate_params(params),
        })

    def tool_result(self, agent: str, tool_name: str, result: str, duration_ms: float):
        self._log(TRACE_TOOL_RESULT, {
            "agent": agent,
            "tool": tool_name,
            "result_preview": result[:300],
            "result_length": len(result),
            "duration_ms": round(duration_ms, 1),
        }, duration_ms=duration_ms)

    def agent_output(self, name: str, output: str):
        self._log(TRACE_AGENT_OUTPUT, {
            "agent": name,
            "output_preview": output[:300],
            "output_length": len(output),
        })

    def agent_done(self, name: str):
        t = time.time()
        elapsed = 0.0
        if name in self._agent_starts:
            elapsed = round((t - self._agent_starts.pop(name)) * 1000, 1)
        self._log(TRACE_AGENT_DONE, {
            "agent": name,
            "duration_ms": elapsed,
        }, duration_ms=elapsed)

    def escalation(self, agent: str, triggered: bool, reason: str = "", details: dict | None = None):
        self._log(TRACE_ESCALATION, {
            "agent": agent,
            "triggered": triggered,
            "reason": reason,
            "details": details or {},
        })

    def validation(self, passed: bool, reason: str = "", path: str = ""):
        self._log(TRACE_VALIDATION, {
            "passed": passed,
            "reason": reason,
            "path": path,
        })

    def memory_write(self, layer: str, target: str, summary: str):
        self._log(TRACE_MEMORY_WRITE, {
            "layer": layer,
            "target": target,
            "summary": summary,
        })

    def node_complete(self, node_name: str, duration_ms: float):
        self._log(TRACE_NODE_COMPLETE, {
            "node": node_name,
            "duration_ms": round(duration_ms, 1),
        }, duration_ms=duration_ms)

    def error(self, node: str, message: str):
        self._log(TRACE_ERROR, {
            "node": node,
            "message": str(message)[:300],
        })

    def request_done(self, total_duration_ms: float):
        self._log(TRACE_REQUEST_DONE, {
            "total_duration_ms": round(total_duration_ms, 1),
            "total_events": self._seq,
            "agent_count": self._count_agent_starts(),
        }, duration_ms=total_duration_ms)

    # ─── 工具方法 ───

    def _truncate_params(self, params: dict) -> dict:
        """截断过长的参数值（处理不可序列化对象）"""
        truncated = {}
        for k, v in params.items():
            try:
                if isinstance(v, str) and len(v) > 200:
                    truncated[k] = v[:200] + "..."
                elif isinstance(v, (list, dict)):
                    s = json.dumps(v, ensure_ascii=False)
                    if len(s) > 200:
                        truncated[k] = s[:200] + "..."
                    else:
                        truncated[k] = v
                elif isinstance(v, (int, float, bool, type(None))):
                    truncated[k] = v
                else:
                    # 不可序列化对象（如 AsyncCallbackManager）→ 转字符串
                    s = str(v)
                    truncated[k] = s[:200] + "..." if len(s) > 200 else s
            except Exception:
                truncated[k] = f"<{type(v).__name__}>"
        return truncated

    def _count_agent_starts(self) -> int:
        return sum(1 for e in self._events if e.type == TRACE_AGENT_START)

    def to_list(self) -> list[dict]:
        return [asdict(e) for e in self._events]

    def to_json(self) -> str:
        return json.dumps(self.to_list(), ensure_ascii=False, default=str)

    def total_duration(self) -> float:
        return round((time.time() - self._start) * 1000, 1)

    @property
    def seq(self) -> int:
        return self._seq

    # ─── 数据飞轮：持久化 ───

    def save(self):
        """同步保存 trace 到 SQLite（兼容旧调用）。"""
        self._save_to_db()

    async def save_async(self):
        """异步保存 trace（不阻塞主流程），使用线程池执行 SQLite 写入。"""
        import asyncio
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._save_to_db)

    def _save_to_db(self):
        """实际的 SQLite 写入逻辑（同步，在线程池中运行）。"""
        try:
            from app.flywheel.db import get_db
            db = get_db()

            # 从事件中提取关键字段
            intent = ""
            agent = ""
            confidence = 0.0
            path_level = ""
            token_count = 0
            for ev in self._events:
                d = ev.data
                if ev.type == TRACE_INTENT:
                    intent = d.get("l2_intent", "")
                    agent = d.get("routed_agent", "")
                    confidence = d.get("confidence", 0.0)
                    path_level = d.get("path_level", "")
                elif ev.type == TRACE_AGENT_OUTPUT:
                    token_count += d.get("output_length", 0) // 2  # 中文字符 ≈ 2 byte/token

            request_data = {
                "session_id": self._session_id,
                "user_id": self._user_id,
                "message": self._message,
                "intent": intent,
                "agent": agent,
                "confidence": confidence,
                "path_level": path_level,
                "duration_ms": self.total_duration(),
                "token_count": token_count,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            request_id = db.save_request(self.trace_id, request_data)
            if request_id:
                db.save_traces(request_id, self.to_list())
        except Exception:
            pass  # 飞轮存储失败不应影响主流程


# ─── 请求上下文 ───

_trace_logger: ContextVar[TraceLogger | None] = ContextVar("trace_logger", default=None)


def set_trace(logger: TraceLogger | None):
    _trace_logger.set(logger)


def get_trace() -> TraceLogger | None:
    return _trace_logger.get()


def get_trace_id() -> str:
    """获取当前请求的 trace_id。"""
    logger = get_trace()
    return logger.trace_id if logger else ""


def trace_event(event_type: str, data: dict):
    """快速提交一条未分类 trace（用于特殊情况）"""
    logger = get_trace()
    if logger:
        logger._log(event_type, data)
