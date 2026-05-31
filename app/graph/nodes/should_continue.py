"""should_continue — 判断下一步动作

重试耗尽或正常完成都结束当前流程。
"""
from app.graph.state import AgentState


def should_continue(state: AgentState) -> dict:
    return {"next_action": "done"}
