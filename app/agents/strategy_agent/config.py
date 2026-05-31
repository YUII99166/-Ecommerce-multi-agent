"""strategy_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "strategy_agent",
    "label": "运营策略助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "促销策略、定价建议、推荐策略建议",
}
