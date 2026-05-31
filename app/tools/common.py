"""common — 全局共享工具"""

import json
from langchain_core.tools import tool


@tool
def knowledge_search(query: str) -> str:
    """检索知识库（FAQ/政策/商品知识），返回相关文档片段"""
    # TODO: 替换为真实 RAG 检索
    db = {
        "退货": "本平台支持7天无理由退货，商品需保持完好不影响二次销售。部分商品（内衣、食品等）除外。",
        "换货": "换货流程：提交换货申请 → 审核 → 寄回商品 → 发出新品。全程约3-5个工作日。",
        "退款": "退款原路返回，一般1-7个工作日到账。信用卡退款可能需要更长时间，具体以发卡行通知为准。",
        "发票": "可在下单时选择开具电子发票，也可在订单完成后30天内补开。电子发票与纸质发票具有同等法律效力。",
        "会员": "会员等级：普通会员 → 黄金会员（成长值2000）→ 钻石会员（成长值10000）。等级越高，权益越多。",
        "正品": "本平台承诺所有商品均为正品，支持专柜验货。假一赔十。",
        "物流": "工作日16:00前下单，当天发货。普通快递3-5天送达，顺丰2-3天送达。",
        "价保": "部分商品支持7天价保，价保期内降价可申请退差价。具体以商品页标注为准。",
    }
    for keyword, answer in db.items():
        if keyword in query:
            return answer
    return f"没有找到与「{query}」相关的知识库信息"


@tool
def get_current_time() -> str:
    """获取当前日期时间"""
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@tool
def calculator(expression: str) -> str:
    """计算数学表达式，如 '200 * 0.85' 或 '(8999 - 500) / 10000'"""
    try:
        result = eval(expression, {"__builtins__": {}}, {})
        return str(result)
    except Exception as e:
        return f"计算失败: {e}"
