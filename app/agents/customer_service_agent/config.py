"""customer_service_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "customer_service_agent",
    "label": "客服助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": ["knowledge_search"],
    "prompt_file": "system.md",
    "description": "退货/换货/退款政策、发票、会员、投诉受理",
}
