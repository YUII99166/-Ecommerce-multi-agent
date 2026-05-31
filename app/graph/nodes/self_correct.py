"""self_correct — 自纠错

在上轮 messages 末尾追加 SystemMessage 反馈，然后重走 Agent。
retry_count ≥ 1 时不再重试，放行到 should_continue。
"""

from langchain_core.messages import SystemMessage

from app.graph.state import AgentState
from app.prompt import SELF_CORRECT_FEEDBACK


def self_correct(state: AgentState) -> dict:
    messages = list(state.get("messages", []))
    feedback = state.get("validation_reason", "回答质量不合格")

    messages.append(SystemMessage(
        content=SELF_CORRECT_FEEDBACK.format(reason=feedback),
    ))

    return {
        "messages": messages,
        "retry_count": state.get("retry_count", 0) + 1,
    }
