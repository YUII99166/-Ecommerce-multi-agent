"""intent_router — 三级意图识别（L1 领域 → L2 类目 → L3 话题）

流水线：
  预设精确匹配(0ms) → 关键词正则(0ms) → LLM 三级分类(5s超时)
  低置信度(0.5~0.8) → 反问澄清
  超时/失败 → keyword_fallback
"""

import asyncio
import json
import re
from functools import lru_cache

from langchain_core.messages import SystemMessage

from app.graph.state import AgentState
from app.graph.router.intents import (
    L1_CATEGORIES,
    L2_INTENTS,
    INTENT_ROUTE_MAP,
    INTENT_TO_TOPICS,
    AGENT_PHASES,
    PATH_MAP,
)
from app.config import get_settings
from app.llm import llm
from app.prompt import INTENT_ROUTER as PROMPT
from app.trace import get_trace
from app.logger import log


def _phase_int(p: str) -> int:
    try:
        return int(p.replace("phase", ""))
    except (ValueError, AttributeError):
        return 1


# ════════════════════════════════════════════
# 规则层（预设 + 关键词）
# ════════════════════════════════════════════

_PRESET_MAP: dict[str, dict] = {}
_PRESET_BUILT = False


def _build_preset_map():
    global _PRESET_MAP, _PRESET_BUILT
    if _PRESET_BUILT:
        return
    _PRESET_BUILT = True
    entries = [
        ("查一下我未付款的订单", "order",       "order_query",  "track_logistics",  "order_agent",    0.98, "normal", ""),
        ("查一下我已签收的订单", "order",       "order_query",  "track_logistics",  "order_agent",    0.98, "normal", ""),
        ("查一下我路上的快递",   "order",       "order_query",  "track_logistics",  "order_agent",    0.98, "normal", ""),
        ("查我所有订单",         "order",       "order_query",  "view_all",         "order_agent",    0.98, "normal", ""),
        ("查看我的订单",         "order",       "order_query",  "view_all",         "order_agent",    0.98, "normal", ""),
        ("我的订单",             "order",       "order_query",  "view_all",         "order_agent",    0.95, "normal", ""),
        ("退货怎么操作？",       "after_service","return_goods", "check_policy",    "after_sale_agent", 0.98, "full", ""),
        ("我想退货",             "after_service","return_goods","apply_return",    "after_sale_agent", 0.97, "full", ""),
        ("如何退货",             "after_service","return_goods","check_policy",    "after_sale_agent", 0.97, "full", ""),
        ("申请退货",             "after_service","return_goods","apply_return",    "after_sale_agent", 0.97, "full", ""),
        ("我要退款",             "after_service","refund",      "apply_refund",    "after_sale_agent", 0.97, "full", ""),
        ("推荐个手机",           "shopping",    "product_recommend", "by_category","shopping_guide_agent", 0.98, "normal", ""),
        ("推荐个电脑",           "shopping",    "product_recommend", "by_category","shopping_guide_agent", 0.98, "normal", ""),
        ("有什么推荐的",         "shopping",    "product_recommend", "by_category","shopping_guide_agent", 0.95, "normal", ""),
        ("转人工",               "complaint",   "transfer_human","request_human",  "customer_service_agent", 0.98, "full", ""),
        ("找人工客服",           "complaint",   "transfer_human","request_human",  "customer_service_agent", 0.98, "full", ""),
        ("你好",                 "general",     "greeting",      "say_hi",          "general_agent", 0.98, "fast",
         "你好呀！我是小蜜 \U0001f380 查订单、问退货、推荐商品，我都能帮你～"),
        ("您好",                 "general",     "greeting",      "say_hi",          "general_agent", 0.98, "fast",
         "您好呀！我是小蜜 \U0001f380 有什么可以帮您的吗？"),
        ("谢谢",                 "general",     "thanks",        "say_thanks",      "general_agent", 0.98, "fast",
         "不客气～很高兴能帮到您！有需要随时找我哦 \U0001f380"),
        ("再见",                 "general",     "goodbye",       "say_bye",         "general_agent", 0.98, "fast",
         "再见～祝您生活愉快！\U0001f380"),
    ]
    for q, l1, l2, t, agent, conf, path, reply in entries:
        _PRESET_MAP[q] = {
            "rewritten_query": q,
            "coarse_intent": l1,
            "intent": l2,
            "topic": t,
            "current_agent": agent,
            "intent_confidence": conf,
            "intent_candidates": [{"intent": l2, "topic": t, "confidence": conf}],
            "awaiting_clarification": False,
            "clarify_question": "",
            "clarify_options": [],
            "path_level": path,
            "agent_output": reply,
        }


def _preset_match(query: str) -> dict | None:
    _build_preset_map()
    trimmed = query.strip()
    if trimmed in _PRESET_MAP:
        return dict(_PRESET_MAP[trimmed])
    return None


# ── 关键词正则 ──

_KEYWORD_ROUTERS: list[tuple[re.Pattern, dict]] = []
_KEYWORD_ROUTERS_BUILT = False


def _build_keyword_routers():
    global _KEYWORD_ROUTERS, _KEYWORD_ROUTERS_BUILT
    if _KEYWORD_ROUTERS_BUILT:
        return
    _KEYWORD_ROUTERS_BUILT = True
    entries: list[tuple[str, dict]] = [
        (
            r"退货|退款|售后|退钱|退换|七天无理由|质量问题|换货|维修|补发"
            r"|少件|退运费|价保|退差价|退换货|申请退货|申请退款"
            r"|怎么退货|如何退货|退货流程|如何退款|如何退款"
            r"|商品破损|发错货|漏发|少发|质量问题|以次充好",
            {"coarse_intent": "after_service", "intent": "return_goods", "topic": "apply_return",
             "current_agent": "after_sale_agent", "intent_confidence": 0.85, "path_level": "full"},
        ),
        (
            r"未付款|待付款|取消订单|催发货|催单|确认收货|延长收货"
            r"|修改地址|改地址|物流信息|快递单号|配送进度|运单号"
            r"|查订单|查看订单|所有订单|订单列表|我的订单"
            r"|物流|快递|发货|签收|配送|运送中|已签收|运送",
            {"coarse_intent": "order", "intent": "order_query", "topic": "check_status",
             "current_agent": "order_agent", "intent_confidence": 0.85, "path_level": "normal"},
        ),
        (
            r"投诉|举报|给差评|投诉商家|投诉客服|叫经理|经理来|升级处理|我要投诉",
            {"coarse_intent": "complaint", "intent": "complaint", "topic": "complaint_seller",
             "current_agent": "customer_service_agent", "intent_confidence": 0.85, "path_level": "full"},
        ),
        (
            r"转人工|人工客服|人工服务|在线客服|联系客服|找客服|我要找人工",
            {"coarse_intent": "complaint", "intent": "transfer_human", "topic": "request_human",
             "current_agent": "customer_service_agent", "intent_confidence": 0.85, "path_level": "full"},
        ),
        (
            r"推荐(?!价)|什么[手包衣鞋电脑平板手机]好|哪款[好推]"
            r"|性价比高|买什么|有什么推荐|推荐几款|推荐一个"
            r"|挑一个|推荐一下|买个[手包衣鞋电脑平板手机]"
            r"|我想买[个台部]|想买个|打算买",
            {"coarse_intent": "shopping", "intent": "product_recommend", "topic": "by_category",
             "current_agent": "shopping_guide_agent", "intent_confidence": 0.80, "path_level": "normal"},
        ),
        (
            r"参数|规格|尺寸|颜色|内存|容量|配置",
            {"coarse_intent": "shopping", "intent": "product_inquiry", "topic": "ask_detail",
             "current_agent": "shopping_guide_agent", "intent_confidence": 0.75, "path_level": "normal"},
        ),
        (
            r"评价|口碑|评分|好评|好不好用|值得买"
            r"|评价如何|口碑如何|看看评价|看评价|用户评价",
            {"coarse_intent": "shopping", "intent": "review_analysis", "topic": "check_review",
             "current_agent": "review_agent", "intent_confidence": 0.80, "path_level": "normal"},
        ),
        (
            r"比价|凑单|哪家便宜|价格对比|哪个便宜|哪个划算",
            {"coarse_intent": "shopping", "intent": "price_compare", "topic": "compare_price",
             "current_agent": "price_compare_agent", "intent_confidence": 0.80, "path_level": "normal"},
        ),
        (
            r"发票|会员等级|查积分|我的积分|我的优惠券"
            r"|我的收藏|地址管理|账号异常|登录问题|忘记密码|修改密码",
            {"coarse_intent": "customer_service", "intent": "faq_policy", "topic": "return_policy",
             "current_agent": "customer_service_agent", "intent_confidence": 0.80, "path_level": "normal"},
        ),
        (
            r"销售数据|数据分析|销售报告|用户分析|库存分析"
            r"|流量分析|运营报告|周报|月报|数据看板|数据报表",
            {"coarse_intent": "operation", "intent": "data_analysis", "topic": "sales_report",
             "current_agent": "data_analysis_agent", "intent_confidence": 0.85, "path_level": "full"},
        ),
        (
            r"^你好|^您好|早上好|下午好|晚上好|^hi$|^hello$|^在吗|嗨|哈喽|吃了吗|吃了没|吃饭了",
            {"coarse_intent": "general", "intent": "greeting", "topic": "say_hi",
             "current_agent": "general_agent", "intent_confidence": 0.95, "path_level": "fast",
             "agent_output": "你好呀！我是小蜜 \U0001f380 查订单、问退货、推荐商品，我都能帮你～"},
        ),
        (
            r"谢谢|感谢|多谢|辛苦了|辛苦你了|有心了|太感谢了",
            {"coarse_intent": "general", "intent": "thanks", "topic": "say_thanks",
             "current_agent": "general_agent", "intent_confidence": 0.95, "path_level": "fast",
             "agent_output": "不客气～很高兴能帮到您！有需要随时找我哦 \U0001f380"},
        ),
        (
            r"再见|拜拜|bye|下次再聊|先这样|我先走了",
            {"coarse_intent": "general", "intent": "goodbye", "topic": "say_bye",
             "current_agent": "general_agent", "intent_confidence": 0.95, "path_level": "fast",
             "agent_output": "再见～祝您生活愉快！\U0001f380"},
        ),
    ]
    for pattern_str, config in entries:
        _KEYWORD_ROUTERS.append((re.compile(pattern_str), dict(config)))


def _keyword_router(query: str) -> dict | None:
    _build_keyword_routers()
    for pattern, config in _KEYWORD_ROUTERS:
        if pattern.search(query):
            result = dict(config)
            result["rewritten_query"] = query
            result["intent_candidates"] = [{"intent": result["intent"], "topic": result.get("topic", ""), "confidence": result["intent_confidence"]}]
            result["awaiting_clarification"] = False
            result["clarify_question"] = ""
            result["clarify_options"] = []
            result.setdefault("agent_output", "")
            return result
    return None


# ════════════════════════════════════════════
# LLM 工具函数
# ════════════════════════════════════════════

@lru_cache(maxsize=1)
def _build_l1_desc() -> str:
    return "\n".join(f"- {k}: {v}" for k, v in L1_CATEGORIES.items())


@lru_cache(maxsize=1)
def _build_l2_desc() -> str:
    lines = []
    for l1, intents in L2_INTENTS.items():
        lines.append(f"{l1}:")
        for key, desc, topics, _, _ in intents:
            topic_str = ", ".join(f"{t[0]}({t[1]})" for t in topics)
            lines.append(f"  - {key}: {desc} [{topic_str}]")
    return "\n".join(lines)


def _parse_json(text: str) -> dict:
    text = text.replace("```json", "").replace("```", "").strip()
    return json.loads(text)


def _normalize_candidates(candidates: list, primary_intent: str, primary_conf: float) -> list:
    normalized = []
    seen = set()
    normalized.append({"intent": primary_intent, "confidence": primary_conf})
    seen.add(primary_intent)
    for c in candidates or []:
        intent = c.get("l2_intent") or c.get("intent", "")
        conf = float(c.get("confidence", 0.0))
        if intent and intent not in seen:
            normalized.append({"intent": intent, "topic": c.get("topic", ""), "confidence": conf})
            seen.add(intent)
        if len(normalized) >= 3:
            break
    return normalized


def _find_clarify_text(candidates: list) -> tuple[str, list]:
    """从候选列表中生成反问文本"""
    texts = []
    options = []
    for c in candidates[:3]:
        l2 = c.get("intent", "")
        topic = c.get("topic", "")
        # 找描述
        found = False
        for l1, intents in L2_INTENTS.items():
            for intent_def in intents:
                if intent_def[0] == l2:
                    desc = intent_def[1]
                    if topic:
                        for t in intent_def[2]:
                            if t[0] == topic:
                                desc = t[1]
                                break
                    texts.append(desc)
                    options.append({"label": desc, "intent": l2, "topic": topic})
                    found = True
                    break
            if found:
                break
        if not found:
            texts.append(l2)
            options.append({"label": l2, "intent": l2, "topic": topic})
    if len(texts) >= 2:
        return f"请问您是想{texts[0]}还是{texts[1]}？", options
    return "", []


def _keyword_fallback(query: str) -> dict:
    """LLM 超时/异常降级：关键词规则兜底"""
    q = query.lower()
    if any(kw in q for kw in ["退货", "退款", "售后", "退钱", "退换"]):
        return {"rewritten_query": query, "coarse_intent": "after_service", "intent": "return_goods", "topic": "apply_return", "current_agent": "after_sale_agent", "intent_confidence": 0.6, "intent_candidates": [{"intent": "return_goods", "topic": "apply_return", "confidence": 0.6}], "awaiting_clarification": False, "clarify_question": "", "clarify_options": [], "path_level": "full", "agent_output": "您好，关于退货退款的问题，我可以帮您处理。请问您的订单号是多少？我来为您查询具体的退货政策。"}
    if any(kw in q for kw in ["订单", "物流", "快递", "发货", "查一下"]):
        return {"rewritten_query": query, "coarse_intent": "order", "intent": "order_query", "topic": "check_status", "current_agent": "order_agent", "intent_confidence": 0.6, "intent_candidates": [{"intent": "order_query", "topic": "check_status", "confidence": 0.6}], "awaiting_clarification": False, "clarify_question": "", "clarify_options": [], "path_level": "normal", "agent_output": "我来帮您查询订单信息。请提供订单号，或者我也可以查您最近的订单列表。"}
    if any(kw in q for kw in ["你好", "您好", "hi", "hello", "在吗"]):
        return {"rewritten_query": "", "coarse_intent": "general", "intent": "greeting", "topic": "say_hi", "current_agent": "general_agent", "intent_confidence": 0.8, "intent_candidates": [{"intent": "greeting", "topic": "say_hi", "confidence": 0.8}], "awaiting_clarification": False, "clarify_question": "", "clarify_options": [], "path_level": "fast", "agent_output": "你好呀！我是小蜜 \U0001f380 查订单、问退货、推荐商品，我都能帮你～"}
    return {"rewritten_query": query, "coarse_intent": "general", "intent": "unclear", "topic": "unknown", "current_agent": "general_agent", "intent_confidence": 0.0, "intent_candidates": [{"intent": "unclear", "topic": "unknown", "confidence": 0.0}], "awaiting_clarification": False, "clarify_question": "", "clarify_options": [], "path_level": "fast", "agent_output": "哈哈，不太确定您说的是什么～要不您换个说法？或者我帮您查订单、退换货、推荐商品都可以！"}


# ════════════════════════════════════════════
# 主入口
# ════════════════════════════════════════════

async def intent_router(state: AgentState) -> dict:
    trace = get_trace()
    query = state["messages"][-1].content if state.get("messages") else ""

    # 1. 规则层（0ms）
    fast_result = _preset_match(query) or _keyword_router(query)
    if fast_result:
        intent_phase = AGENT_PHASES.get(fast_result["intent"], "phase1")
        if _phase_int(get_settings().current_phase) >= _phase_int(intent_phase):
            if trace:
                trace.intent(query, fast_result["rewritten_query"],
                             fast_result["coarse_intent"], fast_result["intent"],
                             fast_result["intent_confidence"], fast_result["current_agent"],
                             fast_result["path_level"])
            log.info("fast-route  type=%s  query=%s  intent=%s  topic=%s",
                     "preset" if _preset_match(query) else "keyword",
                     query, fast_result["intent"], fast_result.get("topic", ""))
            return fast_result

    # 2. LLM 三级分类
    rewritten = state.get("rewritten_query", query) or query
    history = _build_history_llm(state.get("messages", []))

    prompt_text = PROMPT.format(
        descriptions=_build_l1_desc(),
        l2_descriptions=_build_l2_desc(),
        history=history,
        query=rewritten,
    )

    try:
        raw = await asyncio.wait_for(llm.ainvoke(prompt_text), timeout=5)
        raw = raw.content.strip()
        result = _parse_json(raw)
    except (asyncio.TimeoutError, json.JSONDecodeError) as e:
        log.info("intent_router fallback  type=%s  query=%s", type(e).__name__, query)
        return _keyword_fallback(query)
    except Exception as e:
        log.info("intent_router fallback  type=%s  query=%s", type(e).__name__, query)
        return _keyword_fallback(query)

    l1 = result.get("l1_intent", "general")
    l2 = result.get("l2_intent", "unclear")
    topic = result.get("topic", "")
    conf = float(result.get("confidence", 0.0))
    candidates = _normalize_candidates(
        result.get("candidates", []),
        primary_intent=l2,
        primary_conf=conf,
    )
    agent_output = result.get("agent_output", "")

    # 3. 低置信 → 反问或兜底
    if conf < 0.5:
        if trace:
            trace.intent(rewritten, rewritten, l1, "unclear (low conf)", conf, "general_agent", "fast")
        return {"rewritten_query": rewritten, "coarse_intent": l1, "intent": "unclear", "topic": "unknown",
                "current_agent": "general_agent", "intent_confidence": 0.0, "intent_candidates": candidates,
                "awaiting_clarification": False, "clarify_question": "", "clarify_options": [],
                "path_level": "fast",
                "agent_output": "不太确定您说的是什么，要不换个说法？我可以帮您查订单、退换货、推荐商品。"}

    # 4. 中等置信 → 反问
    if 0.5 <= conf < 0.8 and len(candidates) >= 2:
        q_text, options = _find_clarify_text(candidates)
        if q_text and options:
            if trace:
                trace.intent(rewritten, rewritten, l1, l2, conf, "clarify", "fast")
            return {"rewritten_query": rewritten, "coarse_intent": l1, "intent": l2, "topic": topic,
                    "current_agent": "general_agent", "intent_confidence": conf, "intent_candidates": candidates,
                    "awaiting_clarification": True, "clarify_question": q_text, "clarify_options": options,
                    "path_level": "fast", "agent_output": q_text}

    # 5. 高置信 → 路由到 Agent
    agent = INTENT_ROUTE_MAP.get(l2, "general_agent")
    intent_phase = AGENT_PHASES.get(l2, "phase1")
    if _phase_int(get_settings().current_phase) < _phase_int(intent_phase):
        messages = state.get("messages", [])
        messages.append(SystemMessage(content=f"注意：用户需要的功能（{l2}）正在开发中。请友好告知用户目前还不支持该功能。"))
        agent = "general_agent"
        agent_output = ""

    path = PATH_MAP.get(l2, "normal")

    if trace:
        trace.intent(rewritten, rewritten, l1, l2, conf, agent, path)

    return {"rewritten_query": rewritten, "coarse_intent": l1, "intent": l2, "topic": topic,
            "current_agent": agent, "intent_confidence": conf, "intent_candidates": candidates,
            "awaiting_clarification": False, "clarify_question": "", "clarify_options": [],
            "path_level": path, "agent_output": agent_output if (conf >= 0.8 and agent_output) else ""}


def _build_history_llm(messages: list) -> str:
    lines = []
    for m in messages[-4:-1]:
        role = "用户" if m.type == "human" else "助手"
        lines.append(f"{role}: {str(m.content)[:200]}")
    return "\n".join(lines)
