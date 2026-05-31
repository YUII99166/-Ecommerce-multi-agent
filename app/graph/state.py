from typing import Literal, TypedDict
from langchain_core.messages import BaseMessage


class AgentState(TypedDict):
    """LangGraph State — 所有节点共享的数据"""

    # ── 对话 ──
    messages: list[BaseMessage]         # 最近 N 轮消息（滑动窗口）
    round_count: int                    # 对话轮次计数

    # ── 用户信息 ──
    user_info: dict                     # 从JWT解析的用户身份
    user_profile: str                   # 用户画像（L3 ChromaDB）
    conversation_summaries: str         # 历史摘要（L3 ChromaDB）

    # ── 路由（三级意图） ──
    recent_messages: list               # 从 Redis 加载的滑动窗口消息
    rewritten_query: str                # 改写后的用户输入
    coarse_intent: str | None           # L1 领域 (order/shopping/after_service/...)
    intent: str | None                  # L2 类目 (order_query/return_goods/...)
    topic: str | None                   # L3 话题 (track_logistics/apply_return/...)
    current_agent: str | None           # 当前路由到的 Agent
    intent_confidence: float            # 意图识别置信度（主候选）
    intent_candidates: list             # top-N 意图候选 [{"intent": ..., "confidence": ..., "topic": ...}]
    awaiting_clarification: bool        # 是否需要反问澄清
    clarify_question: str               # 反问问题文字
    clarify_options: list               # 选项列表 [{"label": "查物流", "intent": "order_query", "topic": "track_logistics"}]

    # ── 查询改写与拆分 ──
    query_rewritten: bool               # 是否经过了改写
    sub_queries: list[str]              # 拆分后的子问题列表
    sub_query_index: int                # 当前处理到第几个子问题
    sub_query_results: list             # 每个子问题的结果
    extracted_entities: dict            # 提取的实体 {order_id, product_name, amount}

    # ── 跨轮上下文（L2 Redis） ──
    key_entities: dict                  # 关键实体（last_order_id, last_product_id 等）

    # ── RAG ──
    rag_context: str                    # 混合检索精排结果（注入到 prompt）

    # ── 输出 ──
    agent_output: str | None            # 子Agent产出
    confidence_text: str                # 置信度文本（供前端meta显示）
    structured_data: list               # 工具返回的结构化数据（订单卡片等）
    validation_pass: bool               # 校验是否通过
    validation_reason: str              # 校验理由

    # ── 升级检测 ──
    human_in_loop: bool                 # 是否需要转人工
    escalation_reason: str              # 升级原因
    escalation_user_id: str             # 升级用户 ID
    escalation_session_id: str          # 升级会话 ID

    # ── 控制 ──
    retry_count: int                    # 重试计数
    path_level: str                     # fast / normal / full
    l2_validation_pending: bool         # L2 LLM 校验待执行（仅 full path）
