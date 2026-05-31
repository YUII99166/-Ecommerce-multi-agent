"""quality_check_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "quality_check_agent",
    "label": "质检助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "检查客服对话质量、生成质检报告、提出改进建议",
}
