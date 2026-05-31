"""price_compare_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "price_compare_agent",
    "label": "比价助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "跨平台/跨店铺比价、查找优惠券、凑单建议、价格趋势",
}
