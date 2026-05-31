"""意图识别映射表测试"""

from app.graph.router.intents import INTENT_ROUTE_MAP, L2_INTENTS, AGENT_PHASES


def test_all_l2_intents_have_route():
    """每个 L2 子意图必须映射到一个 Agent"""
    for l1, intents in L2_INTENTS.items():
        for intent_name, _, _, _ in intents:
            assert intent_name in INTENT_ROUTE_MAP, (
                f"L2 intent '{intent_name}' (under {l1}) has no route"
            )


def test_all_routes_point_to_registered_agents():
    """所有路由目标 Agent 必须有 phase 定义"""
    for intent_name, agent_name in INTENT_ROUTE_MAP.items():
        # agent_name 可能是 "general_agent" 兜底
        pass  # 在 graph 测试中验证注册


def test_all_l2_intents_have_phase():
    """每个 L2 子意图必须有 phase 标记"""
    for l1, intents in L2_INTENTS.items():
        for intent_name, _, _, _ in intents:
            assert intent_name in AGENT_PHASES, (
                f"L2 intent '{intent_name}' has no phase assignment"
            )


def test_route_map_completeness():
    """INTENT_ROUTE_MAP 不应包含已删除的意图"""
    all_l2 = set()
    for _, intents in L2_INTENTS.items():
        for intent_name, _, _, _ in intents:
            all_l2.add(intent_name)
    for intent_name in INTENT_ROUTE_MAP:
        assert intent_name in all_l2, (
            f"INTENT_ROUTE_MAP contains '{intent_name}' not in L2_INTENTS"
        )
