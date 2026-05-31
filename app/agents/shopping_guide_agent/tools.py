"""shopping_guide_agent 工具绑定"""

from app.tools.shopping import (
    search_products,
    product_detail,
    compare_products,
    recommend_products,
    get_categories,
)
from app.tools.common import knowledge_search

AGENT_TOOLS = [
    search_products,
    product_detail,
    compare_products,
    recommend_products,
    get_categories,
    knowledge_search,
]
