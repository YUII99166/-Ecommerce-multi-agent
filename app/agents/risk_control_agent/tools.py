"""risk_control_agent 工具绑定"""

from app.tools.risk import detect_anomaly_orders, fraud_detection, risk_warning

AGENT_TOOLS = [
    detect_anomaly_orders,
    fraud_detection,
    risk_warning,
]
