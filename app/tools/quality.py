"""quality — 质检领域工具"""

import json
from langchain_core.tools import tool
from app.tools._mock import MOCK_CONVERSATION, MOCK_QUALITY_REPORT


@tool
def get_conversation_history(session_id: str) -> str:
    """获取客服对话记录"""
    return json.dumps({"session_id": session_id, "messages": MOCK_CONVERSATION}, ensure_ascii=False)


@tool
def check_service_quality(conversation_id: str) -> str:
    """检查客服对话服务质量"""
    return json.dumps(MOCK_QUALITY_REPORT, ensure_ascii=False)


@tool
def generate_quality_report(agent_name: str = "", date_range: str = "") -> str:
    """生成客服质检报告"""
    return json.dumps({
        "report_id": "QR-" + str(hash(agent_name + date_range))[-8:],
        "agent": agent_name or "全部",
        "period": date_range or "最近7天",
        "总评分": 91.5,
        "评分分布": {"90-100": 120, "80-89": 45, "70-79": 12, "<70": 3},
        "改进建议": [
            "主动问候率需要提升",
            "部分客服回复过长",
        ],
    }, ensure_ascii=False, default=str)
