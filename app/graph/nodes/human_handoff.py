"""human_handoff — 转接人工客服

直接写入排队队列，不经过 interrupt/确认流程。
"""
from datetime import datetime, timezone

from app.graph.state import AgentState

# 复用 app.api.human 的内存存储
from app.api.human import _waiting_queue, _human_messages


def human_handoff(state: AgentState) -> dict:
    reason = state.get("escalation_reason", "")
    if not reason:
        intent = (state.get("intent") or "").lower()
        agent_name = state.get("current_agent") or ""
        if intent in ("complaint", "escalate", "transfer_human"):
            reason = "用户主动要求转人工客服"
        elif agent_name == "after_sale_agent":
            reason = "售后问题需人工审核处理"
        else:
            reason = "当前问题需要人工客服介入处理"

    user_id = state.get("escalation_user_id") or state.get("user_info", {}).get("user_id", "")
    session_id = state.get("escalation_session_id") or state.get("user_info", {}).get("session_id", "")

    # 直接写入排队队列，不中断
    entry = {
        "session_id": session_id,
        "user_id": user_id,
        "nickname": state.get("user_info", {}).get("user_id", user_id),
        "requested_at": datetime.now(timezone.utc).isoformat(),
        "status": "waiting",
        "reason": reason,
    }
    _waiting_queue.append(entry)

    if session_id not in _human_messages:
        _human_messages[session_id] = []
    _human_messages[session_id].append({
        "role": "system",
        "content": f"【升级原因】{reason}",
        "time": datetime.now(timezone.utc).isoformat(),
    })

    return {
        "agent_output": f"已为您转接人工客服，请稍候。原因：{reason}",
        "human_in_loop": True,
    }
