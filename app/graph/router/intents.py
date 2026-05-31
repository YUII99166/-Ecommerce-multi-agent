"""
意图识别 — L1/L2/L3 三级分类清单

L1 领域 → L2 类目 → L3 话题
"""

# ──────────────────────────────────────────────
# L1 大类定义
# ──────────────────────────────────────────────

L1_CATEGORIES = {
    "shopping":      "购物决策 — 逛、看商品、比价格、看评价（未下单）",
    "order":         "订单 — 已下单，查物流、改地址、取消",
    "after_service": "售后服务 — 收货后退换修退款",
    "customer_service": "客服咨询 — FAQ、会员、发票、活动（售前售后通用）",
    "complaint":     "投诉纠纷 — 投诉、举报、差评、转人工（情绪升级）",
    "operation":     "运营后台 — 数据分析、质检、风控、审核、策略",
    "general":       "兜底 — 闲聊、打招呼、无法识别",
}

# ──────────────────────────────────────────────
# L2 + L3 精细分类
# ──────────────────────────────────────────────

# (l2_intent, 说明, L3_话题列表, 路由到的 Agent, 上线阶段)
IntentDef = tuple[str, str, list[tuple[str, str]], str, str]
# L3话题: (topic_key, 说明)

L2_INTENTS: dict[str, list[IntentDef]] = {
    # ── shopping ──
    "shopping": [
        ("product_recommend",  "商品推荐",
         [("by_category", "按品类推荐"), ("by_budget", "按预算推荐"), ("compare", "商品对比"),
          ("similar_find", "找相似/替代"), ("collocation", "搭配推荐")],
         "shopping_guide_agent", "phase2"),
        ("product_inquiry",    "商品咨询（参数/规格）",
         [("ask_detail", "参数/规格/尺寸/颜色")],
         "shopping_guide_agent", "phase2"),
        ("price_compare",      "比价/凑单/找优惠",
         [("compare_price", "跨平台比价"), ("find_coupon", "找优惠券/促销")],
         "price_compare_agent", "phase4"),
        ("review_analysis",    "看评价/口碑/评分",
         [("check_review", "看评价"), ("check_rating", "看评分/销量")],
         "review_agent", "phase2"),
    ],
    # ── order ──
    "order": [
        ("order_query",        "查订单/物流/快递",
         [("check_status", "查订单状态"), ("track_logistics", "查物流/快递"),
          ("view_all", "看全部订单")],
         "order_agent", "phase1"),
        ("order_modify",       "修改订单",
         [("change_address", "修改地址"), ("change_note", "修改备注"),
          ("cancel_order", "取消订单"), ("modify_attr", "修改属性")],
         "order_agent", "phase1"),
        ("order_urge",         "催单",
         [("urge_ship", "催发货"), ("urge_delivery", "催配送")],
         "order_agent", "phase1"),
        ("order_confirm",      "确认收货",
         [("confirm_receipt", "确认收货"), ("extend_receipt", "延长收货")],
         "order_agent", "phase1"),
        ("order_merge_split",  "合并/拆分订单",
         [("merge", "合并订单"), ("split", "先发有货的")],
         "order_agent", "phase2"),
    ],
    # ── after_service ──
    "after_service": [
        ("return_goods",       "退货",
         [("check_policy", "查退货政策"), ("apply_return", "申请退货"),
          ("check_progress", "查退货进度"), ("quality_issue", "质量问题退货")],
         "after_sale_agent", "phase2"),
        ("exchange_goods",     "换货",
         [("apply_exchange", "申请换货"), ("check_exchange", "查换货进度")],
         "after_sale_agent", "phase2"),
        ("refund",             "退款",
         [("apply_refund", "申请退款"), ("refund_status", "查退款进度")],
         "after_sale_agent", "phase2"),
        ("repair",             "维修",
         [("apply_repair", "申请维修")],
         "after_sale_agent", "phase3"),
        ("price_protect",      "价保（退差价）",
         [("apply_protect", "申请价保")],
         "after_sale_agent", "phase3"),
        ("resend",             "补发/少件",
         [("apply_resend", "申请补发")],
         "after_sale_agent", "phase2"),
    ],
    # ── customer_service ──
    "customer_service": [
        ("faq_policy",         "政策咨询",
         [("return_policy", "退货/保修政策"), ("guarantee", "正品/保障"),
          ("activity", "活动咨询")],
         "customer_service_agent", "phase1"),
        ("invoice",            "发票问题",
         [("apply_invoice", "申请发票"), ("check_invoice", "查发票")],
         "customer_service_agent", "phase1"),
        ("member",             "会员/积分",
         [("check_level", "查会员等级"), ("check_points", "查积分"),
          ("check_coupons", "查优惠券"), ("check_favorites", "查收藏")],
         "customer_service_agent", "phase1"),
        ("account",            "账号问题",
         [("login_issue", "登录问题"), ("change_password", "修改密码")],
         "customer_service_agent", "phase1"),
        ("address_manage",     "地址管理",
         [("add_address", "新增地址"), ("delete_address", "删除地址")],
         "customer_service_agent", "phase1"),
    ],
    # ── complaint ──
    "complaint": [
        ("complaint",          "投诉",
         [("complaint_seller", "投诉商家"), ("bad_review", "差评纠纷"),
          ("report_seller", "举报商家")],
         "customer_service_agent", "phase1"),
        ("transfer_human",     "转人工",
         [("request_human", "请求人工客服"), ("escalate", "升级处理")],
         "customer_service_agent", "phase1"),
        ("vent",               "抱怨/发泄",
         [("vent_emotion", "情绪宣泄")],
         "customer_service_agent", "phase1"),
    ],
    # ── operation ──
    "operation": [
        ("data_analysis",      "数据分析",
         [("sales_report", "销售分析"), ("user_analysis", "用户分析"),
          ("inventory_analysis", "库存分析"), ("traffic_analysis", "流量分析")],
         "data_analysis_agent", "phase3"),
        ("quality_check",      "质检",
         [("check_quality", "客服质检"), ("quality_report", "质检报告")],
         "quality_check_agent", "phase3"),
        ("risk_control",       "风控",
         [("detect_anomaly", "异常检测"), ("fraud_detect", "反欺诈"),
          ("risk_warning", "风险预警")],
         "risk_control_agent", "phase4"),
        ("content_review",     "内容审核",
         [("review_product", "商品审核"), ("review_eval", "评价审核"),
          ("review_violation", "违规检测")],
         "content_review_agent", "phase4"),
        ("strategy",           "运营策略",
         [("promo_strategy", "促销策略"), ("price_strategy", "定价建议"),
          ("recommend_strategy", "推荐策略")],
         "strategy_agent", "phase3"),
    ],
    # ── general ──
    "general": [
        ("greeting",           "打招呼/问候",
         [("say_hi", "问候"), ("say_morning", "早安/午安/晚安")],
         "general_agent", "phase1"),
        ("thanks",             "感谢",
         [("say_thanks", "表达感谢")],
         "general_agent", "phase1"),
        ("goodbye",            "告别",
         [("say_bye", "告别")],
         "general_agent", "phase1"),
        ("unclear",            "无法识别",
         [("unknown", "无法理解")],
         "general_agent", "phase1"),
    ],
}

# ──────────────────────────────────────────────
# 路由映射（l2_intent → node name）
# ──────────────────────────────────────────────

INTENT_ROUTE_MAP: dict[str, str] = {}
for l1, intents in L2_INTENTS.items():
    for intent_def in intents:
        INTENT_ROUTE_MAP[intent_def[0]] = intent_def[3]

# ──────────────────────────────────────────────
# L3 话题 → L2 类目 反向映射
# ──────────────────────────────────────────────

TOPIC_TO_INTENT: dict[str, str] = {}
INTENT_TO_TOPICS: dict[str, list[str]] = {}
for l1, intents in L2_INTENTS.items():
    for intent_def in intents:
        l2 = intent_def[0]
        topics = [t[0] for t in intent_def[2]]
        INTENT_TO_TOPICS[l2] = topics
        for t in topics:
            TOPIC_TO_INTENT[t] = l2

# ──────────────────────────────────────────────
# L3 话题描述（给 LLM prompt 用）
# ──────────────────────────────────────────────

def build_topic_desc() -> str:
    """生成 topic 列表描述"""
    lines = []
    for l2, topics in INTENT_TO_TOPICS.items():
        for t in topics:
            lines.append(f"  - {t}")
    return "\n".join(lines)

# ──────────────────────────────────────────────
# Phase 管控
# ──────────────────────────────────────────────

AGENT_PHASES: dict[str, str] = {}
for l1, intents in L2_INTENTS.items():
    for intent_def in intents:
        AGENT_PHASES[intent_def[0]] = intent_def[4]

# ──────────────────────────────────────────────
# 路径等级映射
# ──────────────────────────────────────────────

PATH_MAP: dict[str, str] = {
    # Fast: 社交意图，无需校验
    "greeting": "fast", "thanks": "fast", "goodbye": "fast",
    # Normal: 信息查询类
    "product_recommend": "normal", "product_inquiry": "normal",
    "price_compare": "normal", "review_analysis": "normal",
    "order_query": "normal", "order_modify": "normal",
    "order_urge": "normal", "order_confirm": "normal",
    "order_merge_split": "normal",
    "faq_policy": "normal", "invoice": "normal",
    "member": "normal", "account": "normal", "address_manage": "normal",
    # Full: 售后、投诉、运营
    "return_goods": "full", "exchange_goods": "full", "refund": "full",
    "repair": "full", "price_protect": "full", "resend": "full",
    "complaint": "full", "transfer_human": "full", "vent": "full",
    "data_analysis": "full", "quality_check": "full",
    "risk_control": "full", "content_review": "full", "strategy": "full",
    "unclear": "full",
}
