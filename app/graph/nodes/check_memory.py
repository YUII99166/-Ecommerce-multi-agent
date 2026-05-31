"""check_memory — 加载三层记忆到 AgentState

L2: Redis — session 上下文（扁平 Hash）+ 滑动窗口消息（List）
L3: ChromaDB — 用户画像 + 对话摘要

所有存储操作外包给 app.memory，不在此做 socket 探测。
"""

from app.graph.state import AgentState
from app.memory import load_profile, load_summaries, get_session, get_recent_messages
from app.logger import log
from app.trace import get_trace


def check_memory(state: AgentState) -> dict:
    trace = get_trace()
    user_info = state.get("user_info", {})
    user_id = user_info.get("user_id", "")
    session_id = user_info.get("session_id", "")

    result: dict = {}

    # ── L2: Redis ──
    if session_id:
        try:
            session = get_session(session_id)
            if not session:
                if trace:
                    trace.memory_read("L2", "redis",
                                      f"session {session_id}: 无历史数据")
                return result

            if trace:
                trace.memory_read("L2", "redis",
                                  f"session {session_id}: {len(session)} 个字段",
                                  {"fields": list(session.keys())})

            for field in ("current_agent", "current_intent"):
                if field in session:
                    result[field] = session[field]
            if "round_count" in session:
                try:
                    result["round_count"] = int(session["round_count"])
                except (ValueError, TypeError):
                    pass
            if "awaiting_clarification" in session:
                result["awaiting_clarification"] = session["awaiting_clarification"] == "true"
            if "human_in_loop" in session:
                result["human_in_loop"] = session["human_in_loop"] == "true"

            # key_entities 中存储的跨轮实体
            entities = {}
            for ek in ("last_order_id", "last_product_id"):
                if ek in session:
                    entities[ek] = session[ek]
            if "preferences" in session:
                entities["preferences"] = session["preferences"]
            if entities:
                result["key_entities"] = entities

            # 滑动窗口消息
            recent = get_recent_messages(session_id)
            if recent:
                result["recent_messages"] = recent
                if trace:
                    trace.memory_read("L2", "redis",
                                      f"加载 {len(recent)} 条历史消息")

        except Exception as e:
            log.warning("check_memory redis skip  reason=%s", str(e)[:60])
            if trace:
                trace.error("check_memory", f"redis: {e}")

    # ── L3: ChromaDB ──
    if not user_id:
        result.setdefault("user_profile", "")
        result.setdefault("conversation_summaries", "")
        return result

    try:
        profile = load_profile(user_id)
        summaries = load_summaries(user_id)
        result["user_profile"] = profile
        result["conversation_summaries"] = summaries
        if trace:
            details = {}
            if profile:
                details["profile_lines"] = len(profile.split("\n"))
            if summaries:
                details["summary_count"] = len(summaries.split("\n\n"))
            trace.memory_read("L3", "chromadb",
                              f"user {user_id}: 画像 {'有' if profile else '空'}, "
                              f"摘要 {'有' if summaries else '空'}",
                              details)
    except Exception as e:
        log.warning("check_memory chroma skip  user_id=%s  reason=%s", user_id, str(e)[:60])
        if trace:
            trace.error("check_memory", f"chromadb: {e}")
        result.setdefault("user_profile", "")
        result.setdefault("conversation_summaries", "")

    return result
