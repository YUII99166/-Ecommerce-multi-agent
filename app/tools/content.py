"""content — 内容审核领域工具"""

import json
from langchain_core.tools import tool


@tool
def review_product_description(content: str) -> str:
    """审核商品描述合规性"""
    violations = []
    if any(kw in content for kw in ["第一", "最", "绝对", "永不"]):
        violations.append("含违规极限词（第一/最/绝对/永不）")
    if any(kw in content for kw in ["疗效", "治疗", "治愈"]):
        violations.append("含违规医疗宣传用语")
    return json.dumps({
        "result": "不通过" if violations else "通过",
        "violations": violations or ["无违规"],
        "建议": "请修改违规内容后重新提交" if violations else "内容合规",
    }, ensure_ascii=False)


@tool
def review_user_review(content: str) -> str:
    """审核用户评价合规性"""
    violations = []
    if any(kw in content for kw in ["垃圾", "骗子", "假货", "坑人"]):
        violations.append("含不文明用语")
    if any(kw in content for kw in ["微信", "QQ", "电话"]):
        violations.append("含联系方式")
    return json.dumps({
        "result": "不通过" if violations else "通过",
        "violations": violations or ["无违规"],
    }, ensure_ascii=False)


@tool
def detect_violation(scope: str = "", keyword: str = "") -> str:
    """检测违规商品"""
    return json.dumps({
        "result": "检测完成",
        "检测范围": scope or "全部商品",
        "违规商品数": 3,
        "违规类型": [
            {"type": "虚假宣传", "count": 2},
            {"type": "商标侵权", "count": 1},
        ],
    }, ensure_ascii=False)
