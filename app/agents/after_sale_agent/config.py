"""after_sale_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "after_sale_agent",
    "label": "售后助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "退货/换货/退款申请、维修、补发、价保、售后进度",
}
