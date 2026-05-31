"""content_review_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "content_review_agent",
    "label": "内容审核助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "审核商品描述/用户评价合规性，检测违规商品",
}
