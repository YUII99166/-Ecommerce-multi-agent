"""order_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "order_agent",
    "label": "订单助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "查询订单/物流、改地址、催发货、取消订单",
}
