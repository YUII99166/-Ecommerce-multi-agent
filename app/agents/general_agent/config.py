"""general_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "general_agent",
    "label": "兜底闲聊",
    "type": "simple",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "处理打招呼、感谢、告别等日常闲聊，无法识别的输入",
}
