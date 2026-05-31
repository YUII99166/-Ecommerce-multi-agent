"""data — 数据分析领域工具"""

import json
from langchain_core.tools import tool
from app.tools._mock import MOCK_SALES_DATA


@tool
def sales_report(start_date: str = "", end_date: str = "") -> str:
    """销售数据分析"""
    return json.dumps(MOCK_SALES_DATA, ensure_ascii=False)


@tool
def user_growth_report(start_date: str = "", end_date: str = "") -> str:
    """用户增长/留存分析"""
    return json.dumps({
        "新增用户": 28500,
        "活跃用户": 156000,
        "留存率": {
            "次日留存": "45%",
            "7日留存": "28%",
            "30日留存": "15%",
        },
        "环比": "+5.2%",
    }, ensure_ascii=False)


@tool
def inventory_report(category: str = "") -> str:
    """库存分析"""
    data = {
        "总库存量": 85000,
        "库存周转天数": 32,
        "缺货商品数": 12,
        "滞销商品数": 45,
        "库存预警": [
            {"name": "iPhone 15 Pro", "库存": 1200, "状态": "正常"},
            {"name": "MacBook Air M3", "库存": 800, "状态": "正常"},
            {"name": "AirPods Pro 2", "库存": 3500, "状态": "充足"},
        ],
    }
    if category:
        data["category"] = category
    return json.dumps(data, ensure_ascii=False)


@tool
def traffic_report(start_date: str = "", end_date: str = "") -> str:
    """流量/转化数据分析"""
    return json.dumps({
        "PV": 1250000,
        "UV": 320000,
        "转化率": "3.8%",
        "客单价": "¥285.00",
        "流量来源": {
            "搜索": "42%",
            "推荐": "28%",
            "直接访问": "18%",
            "外部": "12%",
        },
    }, ensure_ascii=False)


@tool
def generate_report(report_type: str, params: str = "") -> str:
    """生成运营报告"""
    return json.dumps({
        "result": f"「{report_type}」报告生成成功",
        "format": "PDF",
        "download_url": f"https://example.com/report/{report_type}_{params}.pdf",
        "生成时间": "2026-05-22 10:00:00",
    }, ensure_ascii=False)
