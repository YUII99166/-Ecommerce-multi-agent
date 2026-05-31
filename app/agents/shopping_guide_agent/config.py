"""shopping_guide_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "shopping_guide_agent",
    "label": "导购助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "推荐商品、解答参数/规格、商品对比、搭配推荐",
}
