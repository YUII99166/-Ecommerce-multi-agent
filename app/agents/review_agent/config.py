"""review_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "review_agent",
    "label": "评价助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "分析评价口碑、提炼优缺点、查询销量数据",
}
