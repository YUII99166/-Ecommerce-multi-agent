"""graph — LangGraph StateGraph 组装

流程（三级意图路由）:
  START → check_memory → query_rewriter → intent_router
    │                    (独立改写节点，  (三级分类: L1领域→L2类目→L3话题
    │                     3s超时)         反问澄清 / 路由到Agent)
    │ (条件: current_agent)
    ├→ [agent 节点们] ── 从 registry 自动生成
    │              │ (fast → update_memory, 跳过全部检查)
    │              │ (normal/full → route_after_agent, 内联升级检测+校验)
    │              ↓
    │       route_after_agent  ← 子问题链 + 内联升级检测 + 输出校验
    │           │          │          │
    │    human_handoff  self_correct  update_memory
    │         │           │              │
    │         └────→ update_memory  ←────┘
    │                      │
    │                      ↓
    │                     END
"""

import asyncio
import time

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from app.graph.state import AgentState
from app.graph.nodes.check_memory import check_memory
from app.graph.nodes.query_rewriter import query_rewriter
from app.graph.nodes.intent_router import intent_router
from app.graph.nodes.update_memory import update_memory
from app.graph.nodes.human_handoff import human_handoff
from app.graph.nodes.self_correct import self_correct

from app.graph.edges import (
    route_from_intent,
    route_after_agent,
    route_from_correct,
)
from app.registry import AGENT_REGISTRY, make_agent_executor
from app.logger import log
from app.trace import get_trace


def _logged(node_fn, name: str):
    """包一层日志：节点耗时 + 关键字段 + 流式阶段事件 + trace。支持 sync 和 async 函数。"""
    if asyncio.iscoroutinefunction(node_fn):
        async def async_wrapper(state: AgentState) -> dict:
            trace = get_trace()
            _emit_stage(name, "start")
            t0 = time.time()
            try:
                result = await node_fn(state)
                elapsed = time.time() - t0
                _emit_stage(name, "done")
                if trace:
                    trace.node_complete(name, elapsed * 1000)
                if elapsed > 1:
                    log.info("node complete  node=%s  duration=%.1fs", name, elapsed)
                return result
            except Exception as e:
                elapsed = time.time() - t0
                _emit_stage(name, "done")
                if trace:
                    trace.error(name, str(e))
                    trace.node_complete(name, elapsed * 1000)
                raise
        async_wrapper.__name__ = f"logged_{name}"
        return async_wrapper
    else:
        def wrapper(state: AgentState) -> dict:
            trace = get_trace()
            _emit_stage(name, "start")
            t0 = time.time()
            try:
                result = node_fn(state)
                elapsed = time.time() - t0
                _emit_stage(name, "done")
                if trace:
                    trace.node_complete(name, elapsed * 1000)
                if elapsed > 1:
                    log.info("node complete  node=%s  duration=%.1fs", name, elapsed)
                return result
            except Exception as e:
                elapsed = time.time() - t0
                _emit_stage(name, "done")
                if trace:
                    trace.error(name, str(e))
                    trace.node_complete(name, elapsed * 1000)
                raise
        wrapper.__name__ = f"logged_{name}"
        return wrapper


def _emit_stage(node_name: str, status: str):
    """向 SSE 队列推送阶段事件（非阻塞）。"""
    from app.graph.stream import get_queue
    q = get_queue()
    if q is not None:
        try:
            q.put_nowait(("stage", {"node": node_name, "status": status}))
        except Exception:
            pass


# ── 构建图 ──

builder = StateGraph(AgentState)

# 非 Agent 节点
builder.add_node("check_memory", _logged(check_memory, "check_memory"))
builder.add_node("query_rewriter", _logged(query_rewriter, "query_rewriter"))
builder.add_node("intent_router", _logged(intent_router, "intent_router"))
builder.add_node("update_memory", _logged(update_memory, "update_memory"))
builder.add_node("human_handoff", _logged(human_handoff, "human_handoff"))
builder.add_node("self_correct", _logged(self_correct, "self_correct"))

# Agent 节点（从 registry 自动生成）
agent_names = list(AGENT_REGISTRY.keys())
for name in agent_names:
    builder.add_node(name, _logged(make_agent_executor(name), name))

# ── 1. 入口 → 记忆加载 → 查询改写 → 三级意图识别 ──
builder.add_edge(START, "check_memory")
builder.add_edge("check_memory", "query_rewriter")
builder.add_edge("query_rewriter", "intent_router")

# ── 2. 意图 → Agent（条件路由）──
intent_path_map = {name: name for name in agent_names}
intent_path_map["update_memory"] = "update_memory"  # intent_router 直接出回复时跳过 Agent
builder.add_conditional_edges(
    "intent_router",
    route_from_intent,
    intent_path_map,
)

# ── 3. Agent → 统一路由（内联升级检测 + 输出校验，取代 2 个独立节点）──
_after_agent_map = {
    "update_memory": "update_memory",
    "human_handoff": "human_handoff",
    "self_correct": "self_correct",
}
for agent in agent_names:
    builder.add_conditional_edges(
        agent,
        route_after_agent,
        _after_agent_map,
    )

# ── 3b. 转人工 → 更新记忆 ──
builder.add_edge("human_handoff", "update_memory")

# ── 3c. 自纠错 → 回到 Agent 重试 / 更新记忆（达到重试上限）──
_agent_map = {name: name for name in agent_names}
_agent_map["update_memory"] = "update_memory"
builder.add_conditional_edges(
    "self_correct",
    route_from_correct,
    _agent_map,
)

# ── 4. 更新记忆 → 结束 ──
builder.add_edge("update_memory", END)

# ── 时间旅行检查点 ──
checkpointer = MemorySaver()

# 编译（interrupt_before 不需要，human_handoff 内部用 interrupt() 显式中断）
graph = builder.compile(checkpointer=checkpointer)


def draw_graph(output_path: str | None = None) -> bytes:
    """生成图流程图 PNG 字节，可选保存到文件。

    在 Jupyter Notebook 中直接显示：
        from IPython.display import Image, display
        display(Image(draw_graph()))
    """
    png_bytes = graph.get_graph().draw_mermaid_png()
    if output_path:
        with open(output_path, "wb") as f:
            f.write(png_bytes)
    return png_bytes
