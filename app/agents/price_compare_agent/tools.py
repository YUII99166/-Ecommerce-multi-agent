"""price_compare_agent 工具绑定"""

from app.tools.price import cross_platform_compare, promotion_query, price_trend

AGENT_TOOLS = [
    cross_platform_compare,
    promotion_query,
    price_trend,
]
