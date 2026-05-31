"""order_agent 工具绑定"""

from app.tools.order import (
    query_order,
    modify_address,
    modify_note,
    expedite_shipping,
    cancel_order,
    confirm_receipt,
    extend_receipt,
    list_recent_orders,
)
from app.tools.common import knowledge_search

AGENT_TOOLS = [
    query_order,
    modify_address,
    modify_note,
    expedite_shipping,
    cancel_order,
    confirm_receipt,
    extend_receipt,
    list_recent_orders,
    knowledge_search,
]
