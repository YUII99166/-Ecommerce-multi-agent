"""after_sale_agent 工具绑定"""

from app.tools.aftersale import (
    apply_return,
    apply_exchange,
    refund_status,
    price_protection,
    resend_items,
    return_policy,
)
from app.tools.common import knowledge_search

AGENT_TOOLS = [
    apply_return,
    apply_exchange,
    refund_status,
    price_protection,
    resend_items,
    return_policy,
    knowledge_search,
]
