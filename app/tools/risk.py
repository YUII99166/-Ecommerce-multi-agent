"""risk — 风控领域工具"""

import json
from langchain_core.tools import tool
from app.tools._mock import MOCK_RISK_ALERTS


@tool
def detect_anomaly_orders(time_range: str = "") -> str:
    """检测异常订单"""
    return json.dumps({
        "result": "检测完成",
        "异常订单数": 2,
        "异常订单": MOCK_RISK_ALERTS,
        "建议": "建议对高危订单进行人工审核",
    }, ensure_ascii=False)


@tool
def fraud_detection(target_id: str = "", target_type: str = "user") -> str:
    """欺诈风险检测"""
    return json.dumps({
        "target_id": target_id or "U-10086",
        "risk_level": "低风险",
        "风险得分": 15,
        "检测项": [
            {"name": "登录行为", "status": "正常", "score": 5},
            {"name": "下单行为", "status": "正常", "score": 5},
            {"name": "支付行为", "status": "正常", "score": 5},
        ],
    }, ensure_ascii=False)


@tool
def risk_warning(level: str = "") -> str:
    """风险预警，查询当前风险预警列表"""
    if level:
        alerts = [a for a in MOCK_RISK_ALERTS if a["level"] == level]
    else:
        alerts = MOCK_RISK_ALERTS
    return json.dumps({"total": len(alerts), "alerts": alerts}, ensure_ascii=False)
