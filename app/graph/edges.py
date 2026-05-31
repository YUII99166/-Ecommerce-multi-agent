"""edges — 条件边路由函数

route_from_intent: 处理反问 + fast path + 正常路由
route_after_agent: 处理子问题链 + 升级检测 + 校验
"""

import re

from app.graph.state import AgentState
from app.registry import AGENT_REGISTRY
from app.trace import get_trace

_VALID_AGENTS = set(AGENT_REGISTRY.keys())


def route_from_intent(state: AgentState) -> str:
    """根据 intent_router 的结果路由

    决策树:
      awaiting_clarification → update_memory（反问内容直接显示）
      agent_output 已就绪   → update_memory（fast path 跳过 Agent）
      其他                   → 对应的 Agent 节点
    """
    trace = get_trace()

    # 反问模式：直接显示，不调 Agent
    if state.get("awaiting_clarification"):
        if trace:
            trace.route("intent_router", "update_memory",
                         f"clarify: {state.get('clarify_question', '')}")
        return "update_memory"

    # Fast path：已含回复，跳过 Agent
    agent_output = state.get("agent_output", "")
    if agent_output:
        if trace:
            trace.route("intent_router", "update_memory",
                         f"fast path: intent={state.get('intent', '?')}")
        return "update_memory"

    # 正常路由
    target = state.get("current_agent") or "general_agent"
    if trace:
        trace.route("intent_router", target,
                     f"intent={state.get('intent', '?')}")
    return target


# ── 内联升级检测 ──

_ESCALATION_REASONS: dict[str, str] = {
    "high_value_return": "退货金额超过300元，需人工审核",
    "signed_return": "已签收订单退货，需人工处理",
    "price_protect": "价保理赔申请，需人工审核",
    "quality_complaint": "质量投诉，需人工介入",
    "transfer_human": "用户主动要求转人工客服",
}

_WARNING_MARKERS = ["错误", "抱歉，我无法", "我不确定", "系统错误", "调用失败"]


def _find_amount_over_300(text: str) -> bool:
    amounts = re.findall(r"(\d+(?:\.\d+)?)\s*元", text)
    for a_str in amounts:
        try:
            if float(a_str) > 300:
                return True
        except ValueError:
            continue
    return False


def _check_escalation(state: AgentState) -> str | None:
    intent = (state.get("intent") or "").lower()
    agent_name = state.get("current_agent") or ""
    output = state.get("agent_output") or ""

    texts = [output]
    for m in state.get("messages", []):
        if hasattr(m, "content") and isinstance(m.content, str):
            texts.append(m.content)
    all_text = "\n".join(texts)

    if "需人工处理" in output or "需要人工" in output or "转人工" in output:
        return _ESCALATION_REASONS["transfer_human"]
    if agent_name == "after_sale_agent" and _find_amount_over_300(all_text):
        return _ESCALATION_REASONS["high_value_return"]
    if agent_name == "after_sale_agent" and re.search(r"(已签收|已完成)", output):
        return _ESCALATION_REASONS["signed_return"]
    if intent == "price_protect":
        return _ESCALATION_REASONS["price_protect"]
    if intent == "quality_complaint":
        return _ESCALATION_REASONS["quality_complaint"]
    if intent in ("complaint", "escalate", "transfer_human"):
        return _ESCALATION_REASONS["transfer_human"]
    return None


def _check_validation(state: AgentState) -> tuple[bool, str]:
    answer = state.get("agent_output", "")
    if not answer:
        return False, "Agent 未产生回答"
    stripped = answer.strip()
    if len(stripped) < 2:
        return False, "回答内容过短"
    for marker in _WARNING_MARKERS:
        if marker in stripped and len(stripped) < 30:
            return False, f"回答含错误标记: {marker}"
    return True, ""


def route_after_agent(state: AgentState) -> str:
    """Agent 执行后的统一路由

    决策树:
      fast path         → update_memory
      有子问题待处理     → 重新路由到对应 Agent（链式处理）
      需转人工           → human_handoff
      full path 校验失败 → self_correct
      其他               → update_memory
    """
    trace = get_trace()
    agent = state.get("current_agent", "?")
    path = state.get("path_level", "normal")

    # 1. Fast path → 跳过所有检查
    if path == "fast":
        if trace:
            trace.route(agent, "update_memory", "fast path: 跳过升级检测和校验")
        return "update_memory"

    # 2. 子问题链：还有未处理的子问题
    sub_queries = state.get("sub_queries", [])
    sub_idx = state.get("sub_query_index", 0)
    if sub_queries and sub_idx + 1 < len(sub_queries):
        # 有下一个子问题，重新路由到意图识别
        # 这里简化处理：直接路由到当前 agent 处理下一个子问题
        # 更完善的方案是重跑 intent_router，但需要改 graph 结构
        next_query = sub_queries[sub_idx + 1]
        from app.graph.router.intents import TOPIC_TO_INTENT, INTENT_ROUTE_MAP
        # 简单关键词匹配找出下一个子问题的 agent
        q = next_query.lower()
        next_agent = "general_agent"
        if any(kw in q for kw in ["退货", "退款", "售后"]):
            next_agent = "after_sale_agent"
        elif any(kw in q for kw in ["订单", "物流", "快递"]):
            next_agent = "order_agent"
        elif any(kw in q for kw in ["推荐", "买", "商品"]):
            next_agent = "shopping_guide_agent"

        if trace:
            trace.route(agent, next_agent, f"sub_query[{sub_idx+1}]: {next_query}")
        return next_agent

    # 3. 升级检测
    escalate_reason = _check_escalation(state)
    if escalate_reason:
        if trace:
            trace.route(agent, "human_handoff", f"需转人工: {escalate_reason}")
        state["agent_output"] = f"【需要人工处理】{escalate_reason}"
        state["escalation_reason"] = escalate_reason
        return "human_handoff"

    if trace:
        trace.escalation(agent, False, "无匹配规则", {"checked_rules": 5})

    # 4. 输出校验
    v_pass, v_reason = _check_validation(state)
    if trace:
        trace.validation(v_pass, v_reason, path)

    retry_count = state.get("retry_count", 0)
    if path == "full" and not v_pass and retry_count < 1:
        if trace:
            trace.route(agent, "self_correct", f"full path 校验失败，第 {retry_count + 1} 次重试")
        return "self_correct"

    if trace:
        trace.route(agent, "update_memory",
                     f"{'校验通过' if v_pass else '校验失败，但放行'} → 更新记忆")
    return "update_memory"


def route_from_escalation(state: AgentState) -> str:
    if state.get("human_in_loop", False):
        return "human_handoff"
    return "update_memory"


def route_from_validate(state: AgentState) -> str:
    return "update_memory"


def route_from_correct(state: AgentState) -> str:
    trace = get_trace()
    retry_count = state.get("retry_count", 0)
    if retry_count >= 2:
        if trace:
            trace.route("self_correct", "update_memory", f"重试 {retry_count} 次达到上限，放行")
        return "update_memory"
    agent = state.get("current_agent", "general_agent")
    if trace:
        trace.route("self_correct", agent, f"第 {retry_count} 次重试 → {agent}")
    return agent
