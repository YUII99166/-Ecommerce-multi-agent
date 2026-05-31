"""update_memory — 写入三层记忆 + 对话摘要（每10轮）

L2: Redis — 会话上下文 + 关键实体 + 消息滑动窗口
L3: ChromaDB — 用户画像事实 + 对话摘要（每10轮）

Fast path 跳过摘要。
"""

import json
import threading

from app.graph.state import AgentState
from app.memory import save_fact, save_summary, save_session, push_message
from app.llm import llm
from app.logger import log
from app.prompt import VALIDATE_OUTPUT as PROMPT
from app.trace import get_trace

_SUMMARIZE_PROMPT = """总结这段对话的关键信息：
1. 用户的核心需求是什么
2. 是否已解决
3. 需要记住的重要事实

对话内容：
{messages}"""


def _run_l2_validation(answer: str, query: str, user_id: str, intent: str):
    """后台线程执行 L2 LLM 校验，发现问题仅记录告警。"""
    try:
        raw = llm.invoke(PROMPT.format(answer=answer, query=query)).content.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(raw)
        if not result.get("pass", True):
            log.warning(
                "L2 validation alert  user_id=%s  intent=%s  reason=%s",
                user_id, intent, result.get("reason", ""),
            )
    except Exception as e:
        log.debug("L2 validation skip  reason=%s", str(e)[:60])


def _last_user_message(messages: list) -> str:
    for m in reversed(messages):
        if hasattr(m, "type") and m.type == "human":
            return str(m.content)[:1000]
    return ""


async def _generate_summary(state: AgentState):
    """每 10 轮生成一次对话摘要，写入 ChromaDB。"""
    if state.get("path_level") == "fast":
        return
    round_count = state.get("round_count", 0)
    if round_count == 0 or round_count % 10 != 0:
        return

    messages = state.get("messages", [])
    text = "\n".join(f"{m.type}: {m.content[:200]}" for m in messages[-20:])

    summary = (await llm.ainvoke(
        _SUMMARIZE_PROMPT.format(messages=text)
    )).content.strip()

    user_id = state.get("user_info", {}).get("user_id", "")
    if user_id and summary:
        start = max(0, round_count - 9)
        try:
            save_summary(
                user_id=user_id,
                summary=summary,
                round_start=start,
                round_end=round_count,
            )
        except Exception as e:
            log.warning("summarize save fail  user_id=%s  reason=%s", user_id, str(e)[:60])


async def update_memory(state: AgentState) -> dict:
    trace = get_trace()
    user_info = state.get("user_info", {})
    user_id = user_info.get("user_id", "")
    session_id = user_info.get("session_id", "")

    # ── L2: Redis ──
    if session_id:
        try:
            context = {
                "current_intent": state.get("intent"),
                "current_agent": state.get("current_agent"),
                "round_count": state.get("round_count", 0),
                "awaiting_clarification": state.get("awaiting_clarification", False),
                "human_in_loop": state.get("human_in_loop", False),
            }
            key_entities = state.get("key_entities", {})

            if user_id:
                save_session(
                    session_id=session_id,
                    user_id=user_id,
                    context=context,
                    key_entities=key_entities or None,
                )
                if trace:
                    trace.memory_write("L2", "redis",
                                       f"session {session_id}: 上下文 + {len(context)} 字段")

            user_msg = _last_user_message(state.get("messages", []))
            if user_msg:
                push_message(session_id, "user", user_msg)

            agent_output = state.get("agent_output") or ""
            if agent_output:
                push_message(session_id, "assistant", agent_output)

        except Exception as e:
            log.warning("update_memory redis skip  reason=%s", str(e)[:60])
            if trace:
                trace.error("update_memory", f"redis: {e}")

    # ── L3: ChromaDB 写入事实 ──
    intent = state.get("intent", "")
    if user_id and intent and intent not in ("unclear", "", None):
        try:
            save_fact(
                user_id=user_id,
                fact=f"用户咨询了：{intent}",
                category="conversation",
                agent=state.get("current_agent", "system"),
            )
            if trace:
                trace.memory_write("L3", "chromadb",
                                   f"用户画像事实: 用户咨询了[{intent}]")
        except Exception as e:
            log.warning("update_memory chroma skip  reason=%s", str(e)[:60])
            if trace:
                trace.error("update_memory", f"chromadb: {e}")

    # ── 对话摘要（每10轮）──
    try:
        await _generate_summary(state)
    except Exception as e:
        log.debug("summarize skip  reason=%s", str(e)[:60])

    # ── Full path: 后台 L2 LLM 校验（不阻塞返回）──
    if state.get("l2_validation_pending") and user_id:
        answer = state.get("agent_output") or ""
        user_msg = _last_user_message(state.get("messages", []))
        if answer and user_msg:
            if trace:
                trace.memory_write("L2", "async_validation",
                                   f"后台启动物质校验: intent={intent}")
            t = threading.Thread(
                target=_run_l2_validation,
                args=(answer, user_msg, user_id, intent),
                daemon=True,
            )
            t.start()

    return {}
