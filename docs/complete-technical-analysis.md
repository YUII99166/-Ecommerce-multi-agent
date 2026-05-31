# 电商助手多智能体系统 — 完整技术分析

> 版本：v2.0
> 日期：2026-05-23
> 覆盖：项目全景、Agent 设计哲学、RAG、记忆系统、执行流程、语音扩展方案

---

## 目录

1. [项目全景](#1-项目全景)
2. [核心架构：LangGraph 状态机](#2-核心架构langgraph-状态机)
3. [Agent 系统全览](#3-agent-系统全览)
4. [Agent 核心理念与设计哲学](#4-agent-核心理念与设计哲学)
5. [意图识别系统](#5-意图识别系统)
6. [RAG 系统：混合检索](#6-rag-系统混合检索)
7. [三层记忆系统](#7-三层记忆系统)
8. [完整执行流程](#8-完整执行流程)
9. [流式输出与 SSE](#9-流式输出与-sse)
10. [路径等级与自纠错](#10-路径等级与自纠错)
11. [语音多模态扩展方案](#11-语音多模态扩展方案)
12. [已发现的问题与改进建议](#12-已发现的问题与改进建议)

---

## 1. 项目全景

### 1.1 定位

电商助手的多 Agent 协作系统，覆盖**买家侧**（导购、订单、售后、客服）和**平台运营侧**（风控、质检、数据分析、内容审核）。通过 LangGraph 状态机构造一个可编排、可中断、可回溯的多 Agent 流水线。

### 1.2 总体架构

```
用户输入
    │
    ▼
┌─────────────────────────────────────────────────────┐
│  1. 记忆加载层 (check_memory)                       │
│     ├─ L2: Redis 加载会话上下文                     │
│     └─ L3: ChromaDB 加载用户画像 + 对话摘要         │
├─────────────────────────────────────────────────────┤
│  2. 意图识别层 (intent_router)                      │
│     ├─ 查询改写（指代消解）                          │
│     └─ L1/L2 意图分类 + 路由                        │
├─────────────────────────────────────────────────────┤
│  3. Agent 执行层                                    │
│     ├─ 路由到对应 Agent 节点                        │
│     ├─ 注入 RAG 上下文                              │
│     └─ 执行 React Agent + 工具调用                  │
├─────────────────────────────────────────────────────┤
│  4. 升级检测层 (escalation_check)                   │
│     ├─ 规则引擎（金额 >300、已签收退货等）           │
│     └─ 需要转人工 → interrupt 暂停图               │
├─────────────────────────────────────────────────────┤
│  5. 校验输出层 (validate_output)                    │
│     ├─ L1 规则校验（空内容、过短、错误标记）        │
│     └─ L2 LLM 校验（异步、不阻塞）                  │
├─────────────────────────────────────────────────────┤
│  6. 记忆持久化层 (update_memory)                    │
│     ├─ L2 Redis 写入会话上下文 + 滑动窗口消息       │
│     └─ L3 ChromaDB 写入画像事实 + 对话摘要          │
├─────────────────────────────────────────────────────┤
│  7. 输出                                            │
│     └─ 返回 agent_output + structured_data          │
└─────────────────────────────────────────────────────┘
```

### 1.3 技术栈

| 层次 | 技术选型 | 说明 |
|------|---------|------|
| 编排框架 | **LangGraph** | 状态机图编排，支持 Checkpoint / 时间旅行 / interrupt |
| LLM 框架 | **LangChain** | create_react_agent、tool 装饰器、ChatOpenAI |
| LLM 模型 | **GPT-4o / DeepSeek** | 支持标准 OpenAI API 格式 |
| Embedding | **text-embedding-3-small** | 云端 Embedding API |
| 向量库 | **ChromaDB** | 本地持久化，两个 Collection |
| 缓存层 | **Redis** | 会话上下文、消息窗口、画像缓存 |
| 全文检索 | **BM25** (jieba + rank_bm25) | 关键词召回，与向量检索互补 |
| Re-ranker | **RRF / SiliconFlow / DashScope** | 多路召回后精排 |
| 服务框架 | **FastAPI** | REST + SSE 流式输出 |
| 部署 | **Docker Compose** | ChromaDB + Redis + 应用 |

---

## 2. 核心架构：LangGraph 状态机

### 2.1 状态定义 (AgentState)

所有节点共享的 TypedDict，是整个系统的**数据总线**。

```python
class AgentState(TypedDict):
    messages: list[BaseMessage]       # 对话消息（滑动窗口）
    round_count: int                  # 轮次计数
    user_info: dict                   # 用户身份
    user_profile: str                 # L3 用户画像（ChromaDB）
    conversation_summaries: str       # L3 对话摘要（ChromaDB）
    rewritten_query: str              # 改写后的用户输入
    coarse_intent: str | None         # L1 粗分类
    intent: str | None                # L2 精确意图
    current_agent: str | None         # 路由到的 Agent
    intent_confidence: float          # 置信度
    key_entities: dict                # 跨轮关键实体
    rag_context: str                  # RAG 注入上下文
    agent_output: str | None          # Agent 产出
    structured_data: list             # 结构化数据（订单卡片等）
    validation_pass: bool             # 校验是否通过
    human_in_loop: bool               # 是否转人工
    path_level: str                   # fast / normal / full
    retry_count: int                  # 重试计数
```

**设计哲学**：State 是整个图的"共享黑板"，每个节点读取/写入自己负责的字段。这样做的好处：
- 节点之间解耦：intent_router 只需写 intent，不关心 Agent 如何消费
- 可观测性强：每个 Checkpoint 都保存完整 State 快照
- 时间旅行自然：从任意 Checkpoint 恢复，等价于从那个时刻的 State 恢复

### 2.2 图结构

```
START
  │
  ▼
check_memory ──→ intent_router ──→ [Agent 节点] ──→ escalation_check
  │                                                     │
  │                                                    ├── human_handoff ──→ update_memory ──→ END
  │                                                    │
  │                                                    └── validate_output ──→ update_memory ──→ END
  │
  └── Fast path: Agent 节点 ──→ update_memory ──→ END
```

**关键特征**：
- 所有 Agent 节点从 `AGENT_REGISTRY` **自动生成**，新增 Agent 只需在注册表加一条记录
- 条件边控制路由：`route_from_intent` / `route_from_agent` / `route_from_escalation`
- `human_handoff` 用 `interrupt()` 显式中断，等待人工恢复
- Fast path 跳过 escalation_check 和 validate_output，减少不必要的 LLM 调用

### 2.3 Checkpoint 与时间旅行

```
MemorySaver 记录每个节点的 State 快照
  │
  ├─ 支持回退到任意历史节点重放
  ├─ 支持查看中间状态
  └─ 支持从 interrupt 点恢复
```

**应用场景**：
- 人工审核通过后从中断点恢复执行
- 调试时回溯某轮 Agent 的输出
- 对话历史查看

---

## 3. Agent 系统全览

### 3.1 Agent 总览表

| 序号 | Agent | 类型 | 工具数 | 阶段 | 领域 |
|------|-------|------|--------|------|------|
| 1 | general_agent | simple | 0 | phase1 | 兜底闲聊 |
| 2 | order_agent | react | 9 | phase1 | 订单管理 |
| 3 | customer_service_agent | react | 6 | phase1 | 客服咨询 |
| 4 | shopping_guide_agent | react | 5 | phase2 | 导购推荐 |
| 5 | after_sale_agent | react | 8 | phase2 | 售后处理 |
| 6 | review_agent | react | 3 | phase2 | 评价分析 |
| 7 | data_analysis_agent | react | 5 | phase3 | 数据分析 |
| 8 | quality_check_agent | react | 3 | phase3 | 质检 |
| 9 | strategy_agent | react | 3 | phase3 | 运营策略 |
| 10 | price_compare_agent | react | 3 | phase4 | 比价 |
| 11 | risk_control_agent | react | 3 | phase4 | 风控 |
| 12 | content_review_agent | react | 3 | phase4 | 内容审核 |

### 3.2 Agent 的通用结构

每个 Agent 都是一个独立目录，包含：

```
app/agents/{agent_name}/
  ├── __init__.py
  ├── config.py          # Agent 特定配置（如温度、model）
  ├── system.md          # 角色设定 + 行为规则 + 思考步骤
  └── tools.py           # 工具绑定列表（AGENT_TOOLS）
```

**system.md 设计模板**：

```
# {Agent Name}

## 角色设定
（一段话定义人格、语气、专业领域）

## 核心能力
（列出该 Agent 能处理的操作列表）

## 思考步骤（必须按此顺序）
Step 1 — ...
Step 2 — ...
Step 3 — ...

## 行为规则
1.  ...
2.  ...
3.  ...
```

**tools.py 设计模板**：

```python
from app.tools.{domain} import (
    tool_a, tool_b, tool_c,
)
from app.tools.common import knowledge_search

AGENT_TOOLS = [
    tool_a,
    tool_b,
    tool_c,
    knowledge_search,  # 每个 Agent 都绑定的通用工具
]
```

### 3.3 Agent 注册表 (registry.py)

```python
AGENT_REGISTRY = {
    "order_agent": {"label": "订单助手", "type": "react"},
    "customer_service_agent": {"label": "客服助手", "type": "react"},
    "general_agent": {"label": "兜底闲聊", "type": "simple"},
    # ...
}
```

- `type: react` → 使用 `create_react_agent` 创建带工具调用的 Agent
- `type: simple` → 单次 LLM 调用，无工具绑定

### 3.4 Agent 执行机制 (make_agent_executor)

```python
def make_agent_executor(name: str):
    config = AGENT_REGISTRY[name]
    tools = __import__(f"app.agents.{name}.tools").AGENT_TOOLS
    
    if config["type"] == "react":
        subgraph = create_react_agent(model=llm, tools=tools, prompt=base_prompt)
        async def executor(state):
            state = _inject_rag_context(state)   # 注入 RAG
            return await _run_subgraph(state, subgraph, name)
        return executor
```

关键注入点：`_inject_rag_context` 在用户消息之前插入 `[RAG 相关知识]` 和 `[改写后的用户查询]` 两个 SystemMessage。

---

## 4. Agent 核心理念与设计哲学

### 4.1 设计原则

| 原则 | 说明 |
|------|------|
| **单职责** | 每个 Agent 只处理一个垂直领域，不交叉 |
| **工具即能力边界** | Agent 能做 = 它绑定了哪些工具，没有工具就不会胡说 |
| **Prompt 即行为说明书** | system.md 定义人格、规则、思考模板 |
| **先思考再行动** | 每个 Agent 的 system.md 强制"先检查输入再调工具"的思考链 |
| **纯文本输出** | 所有输出剥离 Markdown，保持纯文本一致性 |

### 4.2 各 Agent 核心设计

#### general_agent（兜底闲聊）

- **类型**：simple（无工具调用）
- **核心理念**：安全兜底。当意图识别不清晰、但用户仍在说话时，用最友好的方式守住体验下限
- **行为**：打招呼、告别、感谢、无法识别的输入
- **路径等级**：fast → 跳过所有检查和校验，不加 RAG

#### order_agent（订单助手）

- **类型**：react（9 个工具）
- **核心理念**：数据优先，不编造。所有回复必须基于工具返回的真实数据
- **行为规则**：
  - 修改操作（改地址、取消订单）必须先和用户确认
  - 没查到就说没查到，不会编造
  - 一次只解决一个问题
- **典型设计**：Intent 判断 → 信息检查 → 工具调用 → 结果呈现

#### customer_service_agent（客服助手）

- **类型**：react（6 个工具）
- **核心理念**：情绪优先。用户可能是来抱怨或生气的，先处理情绪再处理问题
- **行为规则**：
  - 政策类问题先搜知识库
  - 不确定就转人工，不编造
  - 必须验证身份后处理敏感信息
- **人格设定**：5 年经验的资深客服，温柔耐心，擅长接住情绪

#### after_sale_agent（售后助手）

- **类型**：react（8 个工具）
- **核心理念**：规则驱动。售后服务有明确的业务流程（退货/换货/退款），按规则引导用户
- **关键设计**：该 Agent 的执行结果会进入 escalation_check，金额 >300 元或已签收的商品退货会被自动转人工

#### shopping_guide_agent（导购助手）

- **类型**：react（5 个工具）
- **核心理念**：理解用户真实需求，而不是简单搜关键词。用户说的"要一个日常穿的鞋"和"要跑步的鞋"完全不同
- **行为**：推荐 → 参数咨询 → 对比 → 找相似

#### data_analysis_agent（数据分析）

- **类型**：react（5 个工具）
- **核心理念**：数据驱动决策。用工具获取真实数据，做基础分析
- **工具**：销售数据、用户数据、库存数据、流量数据、生成报告

#### risk_control_agent（风控）

- **类型**：react（3 个工具）
- **核心理念**：不误报优于不漏报。风控是防御性系统，宁可延后处理也不错误标记
- **工具**：异常检测、欺诈检测、风险预警

#### price_compare_agent（比价）

- **类型**：react（3 个工具）
- **核心理念**：信息透明度。给用户最清晰的比价信息，让用户做决定
- **工具**：跨平台比价、促销查询、价格趋势

#### content_review_agent（内容审核）

- **类型**：react（3 个工具）
- **核心理念**：客观合规。基于规则和模型判断，不做主观解读
- **工具**：商品描述审核、评价审核、违规检测

#### review_agent（评价分析）

- **类型**：react（3 个工具）
- **核心理念**：帮用户从大量评价中提取价值，而非罗列
- **工具**：评价检索、情感分析、评分分析

#### quality_check_agent（质检）

- **类型**：react（3 个工具）
- **核心理念**：关注服务质量，而非用户是否满意
- **工具**：客服对话记录、服务质量检查、质检报告

#### strategy_agent（运营策略）

- **类型**：react（3 个工具）
- **核心理念**：数据驱动策略。不拍脑袋给建议
- **工具**：促销历史、价格趋势分析、策略建议

### 4.3 Agent 间的关系

```mermaid
用户问题
    │
    ▼
意图识别
    │
    ├── general_agent          ← 兜底，所有其他 Agent 的路由失败目标
    ├── order_agent            ← 订单查询 / 修改
    ├── customer_service_agent ← FAQ / 投诉 / 转人工
    ├── shopping_guide_agent   ← 逛商品 / 推荐
    ├── after_sale_agent       ← 退货/换货/退款，触发 escalation_check
    ├── data_analysis_agent    ← 后台分析
    │
    └── ... （所有 Agent 互不调用，各自独立）
```

**核心原则**：Agent 之间**不直接调用**。所有的路由由 `intent_router` 和 LangGraph 的条件边完成。这避免了循环依赖和 Agent 间通信爆炸。

### 4.4 路由冲突的处理

| 冲突类型 | 用户说 | 可能命中的 Agent | 处理策略 |
|---------|--------|-----------------|---------|
| 语义模糊 | "多少钱" | 导购/比价 | 上下文判断：有商品→比价Agent，无上下文→导购 |
| 边界重叠 | "坏了" | 售后/客服 | 售后Agent 内判断是否有购买记录 |
| 时序相关 | "不想要了" | 订单(取消)/售后(退货) | 看物流状态：未发货→订单，已发货→售后 |

---

## 5. 意图识别系统

### 5.1 分层设计

```
用户消息
    │
    ├── 查询改写（指代消解 + 短句补全）
    │
    ├── L1 分类（7 大类）
    │   ├── shopping:        购物决策
    │   ├── order:           订单
    │   ├── after_service:   售后服务
    │   ├── customer_service: 客服咨询
    │   ├── complaint:       投诉纠纷
    │   ├── operation:       运营后台
    │   └── general:         兜底
    │
    └── L2 意图（70 个场景，每个映射到一个 Agent）
```

### 5.2 一次 LLM 调用完成两件事

`intent_router` 的核心设计：**一次 LLM 调用同时完成改写和分类**。

```python
async def intent_router(state):
    query = state["messages"][-1].content
    history = _build_history(state.get("messages", []))
    
    raw = await llm.ainvoke(PROMPT.format(
        descriptions=L1_desc,
        l2_descriptions=L2_desc,
        history=history,
        query=query,
    ))
    
    result = json.loads(raw.content)
    # → {"rewritten_query": "...", "l1_intent": "...", "l2_intent": "...", "confidence": 0.95}
```

**优势**：
- 减少一次 LLM 调用（改写和分类分开需要两次）
- 改写后的 query 供下游 Agent 使用，分类结果用于路由

**降级策略**：
- 置信度 < 0.5 → 走 `general_agent` 兜底
- LLM 返回非 JSON → 静默降级到 general/unclear
- Phase 管控：未上线的 Agent 返回"功能开发中"

### 5.3 查询改写

```
用户说："那个到哪了"
历史：用户先问了"查一下我的手机订单"
改写 → "查询昨天买的手机订单的物流状态"
```

改写规则：
- 指代词（它/这个/那个/他/她）→ 从历史补全
- 短句（≤5 字）→ 结合最近一轮对话
- 纯语气词（嗯/好的/谢谢）→ 改写为空字符串

### 5.4 路径等级映射

每个 L2 意图映射到一个路径等级，决定执行流程的深度：

| 等级 | 路由 | 校验 | 摘要 | 适用场景 |
|------|------|------|------|---------|
| **fast** | 跳过 escalation 和 validation | 无 | 跳过 | 打招呼、感谢、告别 |
| **normal** | 走 full chain | L1 规则 | 执行 | 信息查询类 |
| **full** | 走 full chain | L1 + L2 | 执行 | 售后、投诉、运营 |

---

## 6. RAG 系统：混合检索

### 6.1 架构

```
                    用户 Query
                        │
              ┌─────────┴──────────┐
              ▼                    ▼
         BM25 召回              向量检索
      (jieba + rank_bm25)     (ChromaDB + Embedding)
         top 30                  top 30
              │                    │
              └────────┬───────────┘
                       ▼
                 合并去重 (按 id)
                       │
                       ▼
                 Re-ranker 精排
              ┌─────────┴──────────┐
              │                    │
          SiliconFlow          RRF 融合
           / DashScope         (无 API key 时)
              │                    │
              └────────┬───────────┘
                       ▼
                   Top 8 结果
                       │
                       ▼
                注入 Agent prompt
```

### 6.2 BM25 召回

基于 **jieba 中文分词 + rank_bm25**，构建关键词倒排索引。

- 索引从 ChromaDB 的 knowledge collection 构建
- 持久化到磁盘（pickle），知识库更新后重建
- 适合：精确关键词匹配、术语搜索、商品名搜索

### 6.3 向量检索

基于 **ChromaDB**，使用云端 Embedding API 生成向量。

- 两个 Collection：`ecommerce_memory`（用户记忆）+ `ecommerce_knowledge`（知识库）
- Cloud Embedding：支持 OpenAI / DeepSeek 兼容格式
- 适合：语义搜索、FAQ 匹配

### 6.4 Re-Ranker

三挡降级策略：

1. **SiliconFlow API** → `BAAI/bge-reranker-v2-m3`（推荐，有免费额度）
2. **DashScope API** → `gte-rerank-hybrid`
3. **本地 RRF 融合** → 无 API key 时自动降级为 Reciprocal Rank Fusion

### 6.5 知识库数据

存储在 `data/rag_knowledge/*.json`，按分类组织：

| 分类 | 内容类型 | 示例 |
|------|---------|------|
| faq | 常见问答 | 退货流程、保修政策 |
| policy | 平台规则 | 退换货政策、价保规则 |
| product | 商品知识 | 参数、规格、使用说明 |
| guide | 操作指南 | 如何退款、如何开发票 |
| promotion | 促销信息 | 618 活动、满减规则 |

---

## 7. 三层记忆系统

### 7.1 架构总览

```
L1: 短期记忆 ─── LangGraph AgentState.messages
    （当前请求的生命周期，请求结束即消失）
    
L2: 中期记忆 ─── Redis
    ├── 会话上下文（扁平 Hash）
    ├── 关键实体（last_order_id, preferences）
    ├── 消息滑动窗口（最近 3 轮，6 条）
    └── 用户画像缓存（ChromaDB 前置缓存）
    TTL: 24h
    
L3: 长期记忆 ─── ChromaDB
    ├── 用户画像事实（user_fact）
    ├── 对话摘要（conversation_summary，每10轮）
    └── 知识库（FAQ / policy / product）
    持久化
```

### 7.2 各层详细设计

#### L1：短期记忆（AgentState）

```python
# 定义在 state.py，节点间共享
{
    "messages": [...],          # 滑动窗口，最近几轮
    "round_count": 5,           # 轮次数
    "user_info": {"user_id": "...", "session_id": "..."},
    "current_agent": "order_agent",
    "agent_output": "...",
    ...
}
```

**生命周期**：一次 LangGraph 调用内有效。调用结束，messages 落盘到 Redis L2，State 被 Checkpoint 持久化但不会跨请求共享。

#### L2：中期记忆（Redis）

```
存储结构：

session:{session_id} → Hash（扁平字段）
  ├── user_id: str
  ├── current_intent: str
  ├── current_agent: str
  ├── round_count: int
  ├── awaiting_clarification: bool
  ├── human_in_loop: bool
  ├── last_order_id: str          # 关键实体
  ├── last_product_id: str        # 关键实体
  ├── preferences: JSON           # 任意 key-value
  ├── created_at: ISO timestamp
  └── updated_at: ISO timestamp
  TTL: 24h

session:{session_id}:msgs → List（滑动窗口）
  最近 6 条消息（3 轮），LPUSH + LTRIM 维护
  TTL: 24h

profile:{user_id} → String（L3 前置缓存）
  TTL: 1h
```

**读取流程**：
```
check_memory 节点
  ├── Redis.get_session(session_id) → 恢复上下文
  ├── Redis.get_messages(session_id) → 恢复消息列表
  ├── Redis.get_cached_profile → 先查缓存
  └── ChromaDB.get_user_profile → 缓存未命中时查 L3
```

**写入流程**：
```
update_memory 节点
  ├── Redis.save_session → 扁平化写入 Hash
  ├── Redis.push_message → LPUSH 到消息列表
  ├── ChromaDB.save_fact → 用户画像事实
  └── ChromaDB.save_summary → 每 10 轮摘要（LLM 生成）
```

#### L3：长期记忆（ChromaDB）

**用户画像事实**：
```python
# 每个用户多条事实
{
    "user_id": "user_123",
    "type": "user_fact",
    "category": "conversation",
    "fact": "用户咨询了：order_query",
    "agent": "order_agent",
    "timestamp": "2026-05-20T10:30:00Z"
}
```

**对话摘要**：
```python
# 每 10 轮生成一条，LLM 总结
{
    "user_id": "user_123",
    "type": "conversation_summary",
    "summary": "用户查询了手机订单的物流信息...",
    "round_start": 1,
    "round_end": 10
}
```

**知识库**：
```python
{
    "doc_id": "faq_return_policy",
    "content": "...退货政策...",
    "category": "faq",
    "tags": "退货,退款,7天无理由"
}
```

---

## 8. 完整执行流程

### 8.1 单轮对话流程

```
用户: "我的手机订单到哪了？"
    │
    ▼
[1] check_memory
    ├── 从 Redis 加载 session_id 对应的上下文
    ├── 从 Redis 加载最近消息（跨轮指代用）
    ├── 从 ChromaDB 加载用户画像（首次加载后 Redis 缓存）
    └── 写入 state: user_profile, recent_messages, key_entities
    │
    ▼
[2] intent_router
    ├── 构造 prompt：L1描述 + L2描述 + 历史 + 用户消息
    ├── LLM 一次调用返回: rewritten_query + l1_intent + l2_intent + confidence
    ├── 改写："我的手机订单到哪了？" → "查询手机订单的物流信息"
    ├── 分类结果: l1=order, l2=order_query, confidence=0.97
    └── 写入 state: rewritten_query, intent, current_agent="order_agent"
    │
    ▼
[3] route_from_intent → 条件边 → 路由到 "order_agent"
    │
    ▼
[4] order_agent (make_agent_executor)
    ├── _inject_rag_context: 注入 [改写后的用户查询] + [RAG 相关知识]
    ├── create_react_agent 执行：
    │   ├── LLM 思考 → 决定调用 query_order 工具
    │   ├── query_order("手机") → 返回订单数据
    │   └── LLM 组织回答 → 生成 agent_output
    ├── 流式输出 token（通过 SSE 推送）
    └── 写入 state: agent_output, structured_data
    │
    ▼
[5] route_from_agent → 条件边
    ├── path_level = "normal"（order_query 是 normal）
    └── 走 "escalation_check"
    │
    ▼
[6] escalation_check
    ├── 检测规则匹配
    ├── order_query + 正常金额 → 不触发
    └── 写入 state: human_in_loop=False
    │
    ▼
[7] route_from_escalation → 条件边 → "validate_output"
    │
    ▼
[8] validate_output
    ├── agent_output 非空 → 通过
    ├── 内容长度 >= 2 → 通过
    └── 写入 state: validation_pass=True
    │
    ▼
[9] update_memory
    ├── Redis.save_session → 更新上下文
    ├── Redis.push_message → 追加到消息窗口
    ├── ChromaDB.save_fact → 写入"用户咨询了：order_query"
    ├── 检查 round_count % 10 == 0 → 判断是否生成摘要
    └── 写入 state: 无变化
    │
    ▼
[10] END → 返回结果给用户
    回复: "您的订单（订单号：20260522XXXX）已由顺丰发出，单号SF1234567890，预计5月24日送达。"
```

### 8.2 需要转人工的流程

```
用户: "我要退货，金额太贵了500多块"
    │
    ├── ...前序流程同上...
    ├── 路由到 after_sale_agent
    ├── Agent 处理 → 构造回复 → "您的退货申请已提交"
    │
    ▼
escalation_check
    ├── 金额 > 300 元 → 触发规则
    └── 写入 state: human_in_loop=True, escalation_reason="退货金额超过300元，需人工审核"
    │
    ▼
route_from_escalation → "human_handoff"

human_handoff
    ├── interrupt() → 暂停图执行
    ├── 等待人工审核
    ├── 恢复后写入排队队列
    └── 写入 state: agent_output="已为您转接人工客服..."
    │
    ▼
update_memory → END
```

### 8.3 Fast Path 流程

```
用户: "你好"
    │
    ├── intent_router → intent=greeting, path_level=fast
    ├── 路由到 general_agent
    ├── general_agent 返回"你好！有什么可以帮你的？"
    │
    ▼
route_from_agent → path_level=fast → 跳过 escalation 和 validation
    │
    ▼
update_memory → END
```

---

## 9. 流式输出与 SSE

### 9.1 工作机制

```
     浏览器 SSE                FastAPI SSE Endpoint
    ─────────                ────────────────────
         │                           │
    POST /chat/stream                │
         │                           ▼
         │                 创建一个 asyncio.Queue
         │                  set_queue(queue)
         │                           │
         │                  graph.ainvoke() 后台启动
         │                           │
         │                  ┌─────────────────┐
         │          ┌───────┤ Agent 节点执行  ├───────┐
         │          │       └─────────────────┘       │
         │          │    LLM 每生成一个 token          │
         │          │         queue.put(("token", chunk))
         │          │                                 │
         │   ←─ SSE event ── {type:"t", c:"您的"}     │
         │   ←─ SSE event ── {type:"t", c:"订单"}     │
         │   ←─ SSE event ── {type:"t", c:"已"}       │
         │          │                                 │
         │   ←─ SSE event ── {type:"agent_done"}      │
         │          │                                 │
         │   ←─ SSE event ── {type:"done", reply:"..."}
         │                                           │
```

### 9.2 SSE 事件格式

```json
// Token 流
{"type": "t", "c": "您的"}

// Agent 切换
{"type": "agent_done"}

// 节点状态
{"type": "stage", "node": "intent_router", "status": "done"}

// 完成
{"type": "done", "reply": "...", "intent": "order_query", "agent": "order_agent"}

// 中断
{"type": "interrupt", "reason": "需人工处理", "human_in_loop": true}

// 错误
{"type": "error", "msg": "..."}
```

### 9.3 ContextVar 流队列

使用 `ContextVar` 保证每个请求有自己的队列实例，请求间不干扰。

---

## 10. 路径等级与自纠错

### 10.1 三级路径

| 路径 | 流程 | LLM 调用次数 | 适用 |
|------|------|-------------|------|
| **fast** | check_memory → intent_router → Agent → update_memory | 2 次 | 打招呼、告别 |
| **normal** | + escalation_check + validate_output(L1) + summarize | 2~4 次 | 信息查询 |
| **full** | + L2 LLM 校验（异步） | 3~5 次 | 售后、投诉、运营 |

### 10.2 自纠错机制

```
validate_output 判负
    │
    ▼
self_correct 节点
    ├── 在上轮 messages 末尾追加 SystemMessage 反馈
    ├── retry_count += 1
    └── 返回上一级 Agent → 重新回答

最大重试次数: 1（retry_count >= 1 时放行）
```

**当前问题**：self_correct 节点存在已知 bug（追加了 dict 而非 SystemMessage，已在 code-review 中指出）。

---

## 11. 语音多模态扩展方案

### 11.1 目标架构

将当前纯文本 Agent 系统扩展为语音交互系统：

```
用户(语音) → ASR → 文字 → Agent 系统 → 文字 → TTS → 用户(语音)
                          │
                           └→ 执行工具 → 返回结果
```

### 11.2 全智谱生态方案

**推荐级联方案（测试首选）**：

| 环节 | 服务 | 价格 | 说明 |
|------|------|------|------|
| **ASR** | GLM-ASR-2512 | 0.06 元/分钟 | 中文 CER 7.17%，中英混合识别好 |
| **LLM+Agent** | GLM-4-Flash | **免费** | 支持工具调用（Function Calling） |
| **TTS** | GLM-TTS | 2 元/万字符 | 流式合成，音色自然 |
| **传输** | WebRTC / SSE | — | 音频传输 + 文本流 |

**端到端方案（实验性）**：

| 方案 | 服务 | 价格 | 说明 |
|------|------|------|------|
| **GLM-Realtime** | 智谱 | 0.18 元/分钟（音频） | ASR+LLM+TTS 合一，但需验证工具调用兼容性 |

### 11.3 集成设计

```python
# 前端链路集成（概念）
class VoiceAgentController:
    async def handle_voice_input(audio_bytes):
        # 1. ASR: 语音 → 文字
        text = await glm_asr(audio_bytes)
        
        # 2. 调用现有 Agent 系统
        response = await chat_api(text)
        
        # 3. TTS: 文字 → 语音
        audio_stream = await glm_tts_stream(response.reply)
        
        return audio_stream
    
    async def handle_voice_stream(websocket):
        # 流式处理
        async for audio_chunk in websocket:
            text = await glm_asr_stream(audio_chunk)
            if text and is_sentence_end(text):
                response = await chat_api(text)
                audio = await glm_tts_stream(response.reply)
                await websocket.send(audio)
```

### 11.4 测试成本估算

| 使用量 | ASR | LLM | TTS | 总计 |
|--------|-----|-----|-----|------|
| 10 分钟对话 | 0.6 元 | 免费 | ~1 元 | ~1.6 元 |
| 1 小时测试 | 3.6 元 | 免费 | ~5 元 | ~8.6 元 |

### 11.5 打断（Barge-in）设计

```
状态机四态转换：

IDLE → VAD检测到语音 → LISTENING
LISTENING → 静默尾点 → PROCESSING（ASR完成）
PROCESSING → LLM输出 → SPEAKING（TTS播放）
SPEAKING → VAD检测到打断 → 回到 LISTENING（停TTS）
```

### 11.6 后续数字人扩展

```
语音链路 → TTS + 音素时间戳 → MuseTalk/LivePortrait → WebRTC 视频流
```

---

## 12. 已发现的问题与改进建议

### 12.1 P0 级（运行时必崩）

| 问题 | 文件 | 状态 |
|------|------|------|
| self_correct 追加 dict 而非 SystemMessage | `nodes/self_correct.py:16` | **待修复** |

### 12.2 P1 级（图结构断口）

| 问题 | 说明 | 状态 |
|------|------|------|
| should_continue → intent_router 回边缺失 | 多轮协作无法返回重新路由 | **待修复** |

### 12.3 P2 级（稳定性增强）

| 问题 | 说明 | 状态 |
|------|------|------|
| validate_output json.loads 无保护 | LLM 脏 JSON 会崩溃 | 待处理 |
| Phase 字符串比较 | "phase2" > "phase10" 为 True | 待处理 |
| .env.example 端口不一致 | ChromaDB 端口 8000 vs 8001 | 待修复 |
| 提示词全部硬编码 | 应外置到 prompts/ 目录 | Phase 2 处理 |

### 12.4 架构级建议

| 建议 | 优先级 | 说明 |
|------|--------|------|
| Agent 间职责交叉梳理 | 高 | price_compare 和 strategy 都有"价格趋势"；review_agent 和 content_review 都处理评价 |
| 路由冲突兜底规则 | 中 | 多个 Agent 可处理同一问题时，需要明确的优先级规则 |
| 增加 Fallback 机制 | 中 | 当所有 Agent 无法处理时的兜底策略 |
| 增加日志/监控埋点 | 中 | 当前仅 console 日志，缺乏调用链追踪 |

---

> **附录：相关文件索引**
>
> - 核心配置：`app/config.py`
> - Agent 注册表：`app/registry.py`
> - 图编排：`app/graph/graph.py`
> - 图状态：`app/graph/state.py`
> - 意图路由：`app/graph/router/intents.py`
> - 意图节点：`app/graph/nodes/intent_router.py`
> - 升级检测：`app/graph/nodes/escalation_check.py`
> - 转人工：`app/graph/nodes/human_handoff.py`
> - 输出校验：`app/graph/nodes/validate_output.py`
> - 记忆读取：`app/graph/nodes/check_memory.py`
> - 记忆写入：`app/graph/nodes/update_memory.py`
> - 记忆系统导出：`app/memory/__init__.py`
> - ChromaDB 客户端：`app/memory/chroma_client.py`
> - Redis 客户端：`app/memory/redis_client.py`
> - BM25 索引：`app/memory/bm25_index.py`
> - 混合检索：`app/memory/hybrid_search.py`
> - Re-ranker：`app/memory/reranker.py`
> - RAG 检索器：`app/memory/rag.py`
