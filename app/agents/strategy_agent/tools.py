"""strategy_agent 工具绑定"""

from app.tools.strategy import query_promotion_history, price_trend_analysis, generate_strategy

AGENT_TOOLS = [
    query_promotion_history,
    price_trend_analysis,
    generate_strategy,
]
