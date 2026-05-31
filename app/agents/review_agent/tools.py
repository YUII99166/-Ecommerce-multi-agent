"""review_agent 工具绑定"""

from app.tools.review import query_reviews, sentiment_analysis, product_rating

AGENT_TOOLS = [
    query_reviews,
    sentiment_analysis,
    product_rating,
]
