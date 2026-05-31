"""content_review_agent 工具绑定"""

from app.tools.content import review_product_description, review_user_review, detect_violation

AGENT_TOOLS = [
    review_product_description,
    review_user_review,
    detect_violation,
]
