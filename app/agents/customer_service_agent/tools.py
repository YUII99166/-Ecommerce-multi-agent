"""customer_service_agent 工具绑定"""

from app.tools.common import knowledge_search
from app.tools.customer import member_info, coupon_query, invoice_query, complaint_handle, get_addresses
from app.tools.digital_human import digital_human_speak

AGENT_TOOLS = [
    knowledge_search,
    member_info,
    coupon_query,
    invoice_query,
    complaint_handle,
    get_addresses,
    digital_human_speak,
]
