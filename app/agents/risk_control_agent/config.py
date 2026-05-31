"""risk_control_agent 专用配置"""

from app.config import get_settings

AGENT_CONFIG = {
    "name": "risk_control_agent",
    "label": "风控助手",
    "type": "react",
    "model": get_settings().llm_model,
    "temperature": get_settings().llm_temperature,
    "tools": [],
    "prompt_file": "system.md",
    "description": "检测异常交易、风险预警、反欺诈/刷单检测",
}
