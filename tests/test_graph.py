"""Graph 编译 + 基础路由测试"""

from app.graph.graph import graph
from app.registry import AGENT_REGISTRY


def test_graph_compiles():
    """StateGraph 应能正常编译，不抛出异常"""
    assert graph is not None
    # 检查所有注册的 Agent 是否都在图中
    for name in AGENT_REGISTRY:
        assert name in graph.nodes, f"Agent {name} missing from graph"


def test_agent_registry_has_required_fields():
    """每个 Agent 配置必须包含 label 和 type"""
    for name, config in AGENT_REGISTRY.items():
        assert "label" in config, f"{name} missing label"
        assert "type" in config, f"{name} missing type"
        assert config["type"] in ("simple", "react"), f"{name} has unknown type: {config['type']}"


def test_graph_has_required_nodes():
    """图中应包含所有基础设施节点"""
    required = [
        "check_memory",
        "intent_router",
        "validate_output",
        "self_correct",
        "update_memory",
        "escalation_check",
        "human_handoff",
    ]
    for node in required:
        assert node in graph.nodes, f"Required node {node} missing from graph"
