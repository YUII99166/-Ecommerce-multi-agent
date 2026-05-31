"""quality_check_agent 工具绑定"""

from app.tools.quality import get_conversation_history, check_service_quality, generate_quality_report

AGENT_TOOLS = [
    get_conversation_history,
    check_service_quality,
    generate_quality_report,
]
