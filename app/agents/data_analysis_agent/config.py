"""data_analysis_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "data_analysis_agent",
    "label": "数据分析助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "销售/用户/库存/流量数据分析，生成运营报告",
}
