"""strategy — 运营策略领域工具"""

import json
from langchain_core.tools import tool
from app.tools._mock import MOCK_STRATEGY, MOCK_SALES_DATA


@tool
def query_promotion_history(start_date: str = "", end_date: str = "") -> str:
    """查询历史促销活动数据"""
    return json.dumps({
        "promotions": [
            {"name": "五一促销", "时间": "2026-05-01~2026-05-05", "销售额": 5200000, "环比增长": "+18%"},
            {"name": "春季换新", "时间": "2026-04-10~2026-04-20", "销售额": 4800000, "环比增长": "+12%"},
            {"name": "女王节", "时间": "2026-03-05~2026-03-08", "销售额": 3800000, "环比增长": "+22%"},
        ],
    }, ensure_ascii=False)


@tool
def price_trend_analysis(category: str = "", product_id: str = "") -> str:
    """商品/品类价格趋势分析"""
    return json.dumps({
        "category": category or "全部",
        "平均价格": "¥4,599.00",
        "价格区间": "¥1,899 ~ ¥9,499",
        "趋势": "近3个月价格稳中有降，降幅约3%",
        "建议": "当前价格处于低位，适合促销",
    }, ensure_ascii=False)


@tool
def generate_strategy(goal: str = "", budget: float = 0) -> str:
    """生成运营策略建议"""
    return json.dumps(MOCK_STRATEGY, ensure_ascii=False)
