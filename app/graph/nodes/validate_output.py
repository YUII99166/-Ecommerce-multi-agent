"""validate_output — 轻量规则校验

L1（5ms, 无 LLM）: 规则校验 — 空内容、长度、错误标记、幻觉特征。
Full path 校验失败走 self_correct 重试；Normal/Fast 仅打标记不阻塞。
L2 校验异步执行在 update_memory 中。
"""

from app.graph.state import AgentState
from app.trace import get_trace


def validate_output(state: AgentState) -> dict:
    trace = get_trace()
    answer = state.get("agent_output", "")
    path = state.get("path_level", "normal")
    retry_count = state.get("retry_count", 0)

    # — 规则 1: 空回答 —
    if not answer:
        if trace:
            trace.validation(False, "Agent 未产生回答", path)
        return {"validation_pass": False, "validation_reason": "Agent 未产生回答", "l2_validation_pending": False}

    stripped = answer.strip()
    # — 规则 2: 过短 —
    if len(stripped) < 2:
        if trace:
            trace.validation(False, "回答内容过短", path)
        return {"validation_pass": False, "validation_reason": "回答内容过短", "l2_validation_pending": False}

    # — 规则 3: 错误标记（放宽长度限制，覆盖更长回答） —
    error_markers = ["错误", "抱歉，我无法", "我不确定", "系统错误", "调用失败"]
    for marker in error_markers:
        # 短回答或已回答内容含错误标记都判失败
        if marker in stripped and (len(stripped) < 30 or retry_count > 0):
            if trace:
                trace.validation(False, f"回答含错误标记: {marker}", path)
            return {"validation_pass": False, "validation_reason": f"回答含错误标记: {marker}", "l2_validation_pending": False}

    # — 规则 4: 幻觉特征 — 回答中出现虚构数据标记（如编造订单号格式错误） —
    import re
    fake_order_patterns = [
        r'\b\d{5,8}\b(?!.*(?:订单|编号|号))',  # 孤立数字且未说明是订单号
    ]
    for pattern in fake_order_patterns:
        if re.search(pattern, stripped) and len(stripped) < 100:
            if trace:
                trace.validation(False, "回答可能出现虚构数据", path)
            return {"validation_pass": False, "validation_reason": "回答可能出现虚构数据", "l2_validation_pending": False}

    if trace:
        l2_note = "（L2 验证异步执行）" if path == "full" else ""
        trace.validation(True, f"规则校验通过{l2_note}", path)

    # Full path：标记 L2 校验待执行（update_memory 中异步处理）
    return {
        "validation_pass": True,
        "validation_reason": "",
        "l2_validation_pending": path == "full",
    }
