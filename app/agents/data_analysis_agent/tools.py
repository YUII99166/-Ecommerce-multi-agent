"""data_analysis_agent 工具绑定"""

from app.tools.data import sales_report, user_growth_report, inventory_report, traffic_report, generate_report

AGENT_TOOLS = [
    sales_report,
    user_growth_report,
    inventory_report,
    traffic_report,
    generate_report,
]
