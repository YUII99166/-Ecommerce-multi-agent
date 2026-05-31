"""general_agent 工具绑定"""

from app.tools.common import knowledge_search, get_current_time, calculator

AGENT_TOOLS = [
    knowledge_search,
    get_current_time,
    calculator,
]
