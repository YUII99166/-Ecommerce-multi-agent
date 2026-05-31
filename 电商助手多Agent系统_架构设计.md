# 电商助手多Agent系统 — 架构设计文档

> 版本：v1.2  
> 日期：2026-05-21  
> 状态：需求确认 & 架构设计完成，待 Phase 1 开发

---

## 目录

1. [项目概述](#1-项目概述)
2. [Agent 清单](#2-agent-清单)
3. [分阶段实施计划](#3-分阶段实施计划)
4. [协作模式](#4-协作模式)
5. [技术栈选型](#5-技术栈选型)
6. [LangGraph 图结构设计](#6-langgraph-图结构设计)
7. [节点详细设计](#7-节点详细设计)
8. [完整对话流程](#8-完整对话流程)
9. [记忆系统设计](#9-记忆系统设计)
10. [RAG 检索设计](#10-rag-检索设计)
11. [鉴权设计](#11-鉴权设计)
12. [意图识别系统](#12-意图识别系统)
13. [自纠错机制](#13-自纠错机制)
14. [时间旅行](#14-时间旅行)
15. [思维链 vs 思维树](#15-思维链-vs-思维树)
16. [MCP 集成](#16-mcp-集成)
17. [多模态交互设计](#17-多模态交互设计)
18. [硬编码原则](#18-硬编码原则)
19. [Prompt Engineering 设计原则](#19-prompt-engineering-设计原则)

---

## 1. 项目概述

### 1.1 目标

构建一个电商助手多Agent系统，覆盖**买家侧**和**平台运营侧**，通过多Agent协作提供智能化的电商服务。

### 1.2 范围

| 维度 | 覆盖 |
|---|---|
| 买家侧 | 导购、订单、售后、客服、评价、比价 |
| 平台运营侧 | 风控、质检、数据分析、内容审核、运营策略 |
| 协调层 | 路由调度、记忆管理 |
| **Agent 总数** | **13 个**（含协调层 2 个） |

### 1.3 部署形态

- **独立服务**，不依赖现有电商平台
- **单体架构起步**（Phase 1-2），后期视流量拆微服务
- 对外暴露 REST API + WebSocket 接口

---

## 2. Agent 清单

### 2.1 买家侧 Agent（6 个）

| Agent | 职责 | 上线阶段 |
|---|---|---|
| 导购Agent | 根据用户需求推荐商品，解答商品问题 | Phase 2 |
| 比价Agent | 跨平台/跨店铺比价，找优惠 | Phase 4 |
| 订单Agent | 查询订单状态、物流、修改地址/备注 | Phase 1 |
| 售后Agent | 处理退货/退款/换货申请 | Phase 2 |
| 客服Agent | 解答售前售后常见问题（FAQ） | Phase 1 |
| 评价Agent | 帮助用户分析商品评价，提炼优缺点 | Phase 2 |

### 2.2 平台运营侧 Agent（5 个）

| Agent | 职责 | 上线阶段 |
|---|---|---|
| 风控Agent | 检测异常交易、恶意退款、刷单等 | Phase 4 |
| 客服质检Agent | 检查客服对话质量，给出改进建议 | Phase 3 |
| 数据分析Agent | 分析销售数据、用户行为、库存等 | Phase 3 |
| 内容审核Agent | 审核商品描述、评价、图片等是否违规 | Phase 4 |
| 运营策略Agent | 辅助制定促销策略、推荐策略 | Phase 3 |

### 2.3 协调层组件（2 个）

| 组件 | 职责 | 上线阶段 |
|---|---|---|
| 路由Agent（Supervisor） | 意图识别、分发到子Agent、结果汇总 | Phase 1 |
| 记忆/上下文管理 | 跨Agent共享会话上下文，长短期记忆管理 | Phase 1 |

---

## 3. 分阶段实施计划

```
Phase 1 ─── 核心骨架 ─── 路由 + 记忆 + 客服 + 订单
   │
Phase 2 ─── 买家体验 ─── 导购 + 售后 + 评价
   │
Phase 3 ─── 运营能力 ─── 数据分析 + 质检 + 运营策略
   │
Phase 4 ─── 风控合规 ─── 风控 + 内容审核 + 比价
```

### Phase 1（当前阶段）

| 优先级 | 组件 | 说明 |
|---|---|---|
| P0 | 项目骨架 | FastAPI 服务 + LangGraph 图引擎 |
| P0 | Supervisor 路由节点 | 意图识别 + 路由分发 |
| P0 | 记忆管理 | 短期滑动窗口 + 中期 Redis + 长期 ChromaDB |
| P0 | 客服Agent | FAQ 问答（Mock 数据） |
| P0 | 订单Agent | 订单查询 + 物流查询（Mock 数据） |
| P1 | JWT 鉴权 | 用户认证 + RBAC 权限控制 |
| P1 | WebSocket 接口 | 实时聊天 |
| P2 | 自纠错机制 | 回答质量校验 + 重试 |

---

## 4. 协作模式

### 4.1 总体模式：主从 + 局部流水线（混合模式）

```
                  ┌──────────────────┐
                  │   Supervisor      │  ← 主Agent（路由/调度）
                  └──────┬───────────┘
                         │
          ┌──────────────┼──────────────────┐
          │              │                  │
    ┌─────▼─────┐  ┌────▼─────┐    ┌──────▼──────┐
    │  客服Agent  │  │ 订单Agent │    │ 其他子Agent  │  ← 从Agent
    └─────┬─────┘  └────┬─────┘    └──────┬──────┘
          │              │                  │
          └──────────────┼──────────────────┘
                         ▼
                  ┌──────────────┐
                  │   校验/汇总    │
                  └──────────────┘
```

### 4.2 各层级模式

| 层级 | 模式 | 说明 |
|---|---|---|
| 顶层 | 主从模式 | Supervisor 统一路由到各子Agent |
| 买家流程 | 主从模式 | Supervisor → 导购/订单/售后/客服 |
| 运营流程 | 流水线模式 | 数据分析 → 运营策略 → 执行 |
| 风控流程 | 流水线+黑板 | 多个Agent共享风险数据逐步判定 |

### 4.3 子Agent 回抛机制

子Agent 判断当前消息不属于自己能力范围时，主动回抛给 Supervisor 重新路由：

```
子Agent → 判断"不能处理" → 回抛 Supervisor → 重新意图识别 → 路由到正确Agent
```

---

## 5. 技术栈选型

| 组件 | 选型 | 用途 |
|---|---|---|
| Agent 框架 | LangChain + LangGraph | Agent 编排、图结构、状态管理 |
| Web 服务 | FastAPI | REST API + WebSocket |
| 短期记忆 | 滑动窗口（内存） | 最近 2-5 轮消息 |
| 中期记忆 | Redis | 会话缓存、上下文（TTL 可控）、动态数据（价格/库存） |
| 长期记忆 | ChromaDB（向量数据库） | 用户画像、对话摘要、商品/知识库静态数据 |
| 全文检索 | BM25（自定义实现 / Elasticsearch） | 关键词精确匹配，与向量检索互补 |
| 语义排序 | Cross-encoder Reranker（BAAI/bge-reranker） | 多路召回结果精排，选 Top-K |
| 知识图谱 | Neo4j / 自定义图索引（Phase 4） | 商品-品类-属性复杂关系查询 |
| 鉴权 | JWT + RBAC | 用户认证 + 角色权限 |
| 模型 | 待定（预留接口） | 支持多模型切换 |
| 开发语言 | Python 3.11+ | |

---

## 6. LangGraph 图结构设计

### 6.1 Phase 1 完整图结构

```
                    ┌───────────┐
                    │   START   │
                    └─────┬─────┘
                          │ 用户输入 + JWT
                          ▼
              ┌──────────────────────┐
         ┌───▶│  check_memory        │  ← 从ChromaDB加载画像+摘要
         │    └──────────┬───────────┘
         │               │
         │    ┌──────────▼───────────┐
         │    │  query_rewriter      │  ← 补全指代、去除噪声
         │    └──────────┬───────────┘
         │               │
         │    ┌──────────▼───────────┐
         │    │  intent_router       │  ← 分层意图识别
         │    └──┬───────┬───────┬──┘
         │       │       │       │
         │       ▼       ▼       ▼
         │  ┌──────┐ ┌──────┐ ┌──────┐
         │  │客服   │ │订单  │ │其他  │
         │  │Agent │ │Agent │ │兜底  │
         │  └──┬───┘ └──┬───┘ └──┬───┘
         │     │        │        │
         │    ┌▼────────▼────────▼──┐
         │    │  validate_output    │  ← 校验输出质量
         │    └──┬────────┬─────────┘
         │       │ 通过    │ 不通过
         │       ▼        ▼
         │     ┌──────────────┐
         │     │ self_correct  │  ← 纠错（最多3次）
         │     └──────┬───────┘
         │            │
         │            ▼
         │    ┌──────────────────┐
         │    │  should_continue  │  ← 是否需要进一步操作
         │    └──┬───────┬───────┘
         │  完成  │       │ 需要更多
         │       ▼       ▼
         │    ┌──────┐ ┌──────┐
         │    │更新  │ │回路由│────┘
         │    │记忆  │ │     │
         │    └──┬───┘ └─────┘
         │       │
         │    ┌──▼──────────────┐
         │    │  summarize_if_10 │  ← 满10轮生成摘要
         │    └────────┬─────────┘
         │             │
         │    ┌────────▼────────┐
         │    │      END        │
         └────┤  (返回给用户)    │
              └─────────────────┘
```

### 6.2 节点清单

| 节点 | 类型 | 职责 | 是否 Agent |
|---|---|---|---|
| check_memory | 普通Node | 从ChromaDB加载用户画像+会话摘要 | ❌（单次LLM） |
| query_rewriter | 普通Node | 补全指代、去除情绪化表达 | ❌（单次LLM） |
| intent_router | 条件Node | 分层意图识别 + 路由分发 | ❌（单次LLM） |
| customer_service_agent | ReAct Agent | 客服FAQ问答 | ✅ |
| order_agent | ReAct Agent | 订单查询/修改 | ✅ |
| general_agent | 普通Node | 兜底闲聊 | ❌（单次LLM） |
| validate_output | 普通Node | 校验回答质量 | ❌（单次LLM） |
| self_correct | 普通Node | 重试/纠错逻辑 | ❌（逻辑节点） |
| should_continue | 条件Node | 判断下一步动作 | ❌（单次LLM） |
| update_memory | 普通Node | 写入ChromaDB | ❌（逻辑节点） |
| summarize_if_10 | 普通Node | 满10轮生成摘要 | ❌（单次LLM） |

### 6.3 边与循环

```
边类型              示例                          用途
─────────────────────────────────────────────────────────
普通边              check_memory → intent_router    顺序执行
条件边              intent_router → 各Agent         意图分支
汇聚边              客服Agent → validate_output      多路汇聚
循环边(回路由)      should_continue → intent_router  多轮协作
循环边(纠错)       validate_output → self_correct   自纠错
终止边              update_memory → END             结束
```

### 6.4 Graph 状态定义

```python
class AgentState(TypedDict):
    # 对话
    messages: list                      # 最近2-5轮消息（滑动窗口）
    round_count: int                    # 对话轮次计数
    
    # 用户信息
    user_info: dict                     # 从JWT解析的用户信息
    user_profile: str                   # 用户画像（置顶上下文）
    conversation_summaries: str         # 历史摘要（置顶上下文）
    
    # 路由
    coarse_intent: str | None           # 粗分类意图
    intent: str | None                  # 精确意图
    current_agent: str | None           # 当前Agent
    intent_confidence: float            # 置信度
    
    # 改写
    rewritten_query: str                # 改写后的用户输入
    awaiting_clarification: bool        # 是否在等待澄清
    
    # 输出
    agent_output: str | None            # Agent输出
    validation_pass: bool               # 校验是否通过
    validation_reason: str              # 校验理由
    
    # 控制
    retry_count: int                    # 重试计数
    next_action: Literal["done", "need_more_info", "need_retry"]
    human_in_loop: bool                 # 是否转人工
```

---

## 7. 节点详细设计

### 7.1 check_memory — 记忆加载

**职责**：每次对话开始时，从 ChromaDB 加载用户画像和最近的会话摘要，注入到上下文窗口中。

**上下文窗口结构（置顶设计）**：

```
┌─────────────────────────────────────┐
│  系统提示 (System Prompt)             │  ← 固定
├─────────────────────────────────────┤
│  用户画像 (User Profile)             │  ← 置顶，始终存在
│  ├─ 会员等级: VIP3                  │
│  ├─ 消费偏好: 电子产品、家居         │
│  ├─ 常用地址: 北京朝阳区            │
│  └─ 已知事实: 家里有猫、倾向夜间下单  │
├─────────────────────────────────────┤
│  会话摘要 (Conversation Summary)     │  ← 每10轮刷新
│  └─ "用户咨询了手机订单状态..."      │
├─────────────────────────────────────┤
│  最近对话 (Sliding Window)           │  ← 最近2-5轮完整消息
│  ├─ user: 帮我看看地址改好了吗       │
│  └─ assistant: 已经修改成功...      │
├─────────────────────────────────────┤
│  当前请求                            │  ← 用户最新输入
└─────────────────────────────────────┘
```

### 7.2 query_rewriter — 查询改写

**职责**：在意图识别之前，对用户原始输入进行改写，补全指代、去除噪声。

**触发条件**：
- 消息长度 ≤ 5 个字
- 包含指代词（它、他、这个、那个等）
- 对话轮次 ≥ 2（有指代对象）

**示例**：

| 原始输入 | 改写后 |
|---|---|
| "那个到哪了" | "查询昨天买的手机的物流状态" |
| "东西坏了怎么办" | "咨询商品质量问题，如何退货或换货" |
| "嗯" / "好的" | empty（不做意图识别，继续当前流程） |

### 7.3 intent_router — 分层意图识别

**职责**：分两层进行意图识别，避免13个意图平铺导致LLM混淆。

```
第一层：粗分类（3-4个大类）
    ↓
第二层：精细分类（每个大类内3-5个子意图）
    ↓
路由到对应Agent
```

**第一层 — 粗分类**：

| 大类 | 包含 | 示例 |
|---|---|---|
| buyer | 客服、售后、导购、评价 | "这个手机怎么样" |
| order | 订单查询、物流、改地址 | "帮我查订单" |
| operation | 数据分析、质检、风控 | "这周销量怎么样" |
| general | 闲聊、其他 | "你好" |

**第二层 — 精细分类**（以 buyer 为例）：

| 子意图 | 路由到 | 示例 |
|---|---|---|
| customer_service | 客服Agent | "退货政策是什么" |
| after_sale | 售后Agent | "我要退货" |
| product_inquiry | 导购Agent | "推荐一款手机" |
| review | 评价Agent | "这个商品口碑如何" |

### 7.4 子Agent 实现模式

每个子Agent 采用 LangGraph 的 `create_react_agent` 构建：

```python
# 子Agent = LLM + Tools + ReAct 循环
customer_service_agent = create_react_agent(
    model=llm,
    tools=[search_faq, get_order_info, escalate_to_human],
    system_prompt="你是电商客服助手..."  # 见 PE 设计章节
)
```

**子Agent 的回抛逻辑**：

```
子Agent 收到请求
    │
    ├── 能处理 → 正常执行（调工具 → 回答）
    │
    └── 不能处理 → 设置 hand_off=True
        → Supervisor 重新意图识别
        → 路由到正确的 Agent
```

### 7.5 validate_output — 输出校验

**职责**：校验子Agent的回答质量，决定是否需要纠错。

**校验维度**：
1. 是否回答了用户问题
2. 是否包含错误信息
3. 是否需要进一步查询

### 7.6 should_continue — 继续判断

**职责**：判断当前流程是否结束，还是需要进一步操作。

| 输出 | 下一步 | 场景 |
|---|---|---|
| done | 更新记忆 → 结束 | 单轮问答完成 |
| need_more_info | 回 Supervisor 重新路由 | 需要多Agent协作 |
| need_retry | 走自纠错 | 回答质量不合格 |

---

## 8. 完整对话流程

### 8.1 正常流程示例

```
用户: "帮我看看我买的手机发货了没"
    │
    ▼ check_memory
    加载用户画像: VIP3, 偏好电子产品
    加载会话摘要: (新会话，无摘要)
    │
    ▼ query_rewriter
    "帮我查看最近购买的手机的物流状态"
    │
    ▼ intent_router (第一层 → order)
    ▼ intent_router (第二层 → order_query)
    ▼ 路由到 order_agent
    │
    ▼ order_agent
    ┌─ Thought: 用户要查物流，需要先找到订单
    ├─ Action: get_order_by_user("u_123")
    ├─ Result: ORD-789, 手机, 已发货
    ├─ Thought: 找到了，查物流
    ├─ Action: get_logistics("ORD-789")
    ├─ Result: 顺丰 SF1234567890, 预计明天到达
    └─ Final: "您的手机已发货，顺丰单号SF1234567890，预计明天送达"
    │
    ▼ validate_output → pass
    ▼ should_continue → done
    ▼ summarize_if_10 → 第1轮，不触发
    ▼ update_memory → 记录会话摘要
    ▼ END → 返回用户
```

### 8.2 意图切换流程示例

```
用户: "帮我看看订单"
    → 意图: order_query → 路由到 order_agent
    → 正常处理

用户: "你们退货政策怎么样"
    → order_agent 判断: 不是订单问题
    → 回抛 Supervisor
    → 意图: customer_service → 路由到客服Agent
    → 正常处理
```

### 8.3 自纠错流程示例

```
用户: "手机什么时候到"
    → 路由到 order_agent
    → 查询物流

Agent 回答: "您的手机将在3天后到达"
    ↓
validate_output 校验发现:
- 没有给出具体日期
- 没有提供订单号
- 置信度低
    ↓
self_correct: "回答缺乏具体信息，请补充订单号和预计到达日期"
    ↓
order_agent 重新生成:
"您的订单ORD-789（手机）已通过顺丰发出，
单号SF1234567890，预计2026-05-22 18:00前送达"
    ↓
validate_output → pass
```

---

## 9. 记忆系统设计

### 9.1 三层记忆架构

```
层级         存储           范围           内容             生命周期
────────────────────────────────────────────────────────────────────
L1 短期    滑动窗口(内存)    当前请求    最近2-5轮消息      ~秒级
                                         + 当前意图

L2 中期    Redis            会话级       会话上下文           ~小时级
                                         Agent输出缓存       TTL可控
                                         用户画像缓存

L3 长期    ChromaDB          跨会话      用户画像事实          ~月/年级
                                         对话摘要(每10轮)
                                         知识库(FAQ/政策)
```

### 9.2 短期记忆 — 滑动窗口

```python
# 每次请求只保留最近2-5轮消息
def update_sliding_window(messages, max_rounds=5):
    """保留最近 max_rounds 轮对话"""
    if len(messages) > max_rounds * 2:  # user + assistant
        return messages[-(max_rounds * 2):]
    return messages
```

### 9.3 中期记忆 — Redis

```
Redis Key 结构:

session:{session_id}
├── messages: [{"role": "user", "content": "..."}, ...]
├── user_id: "u_123"
├── context:
│   ├── current_order: "ord_789"
│   ├── current_intent: "order_query"
│   └── preferences: {"lang": "zh-CN"}
└── ttl: 86400 (24h)
```

### 9.4 长期记忆 — ChromaDB

**用户画像**（Agent 自动提取事实）：

```python
# 写入格式
chroma_collection.add(
    documents=["用户家里有猫"],
    metadatas=[{
        "user_id": "u_123",
        "type": "user_fact",
        "agent": "customer_service",
        "timestamp": "2026-05-20T14:30:00",
        "category": "lifestyle"
    }],
    ids=["u_123_fact_001"]
)

# 每次对话开始时检索最近20条事实
# 合并为用户画像，置顶到上下文窗口
```

**对话摘要**（每10轮生成一次）：

```python
chroma_collection.add(
    documents=["用户咨询了手机订单状态，要求修改配送地址到丰巢..."],
    metadatas=[{
        "user_id": "u_123",
        "type": "conversation_summary",
        "round_start": 11,
        "round_end": 20,
        "session_id": "session_abc",
        "timestamp": "2026-05-20T15:00:00"
    }],
    ids=["u_123_summary_002"]
)

# 每次对话开始时检索最近5条摘要
# 按时间顺序排列，置顶到上下文窗口
```

### 9.5 记忆加载流程

```
用户进入会话
    │
    ├── 查 Redis → 获取会话上下文（如有）
    │
    ├── 查 ChromaDB → 检索用户画像（最近20条事实）
    │   └── → 格式化为 "用户画像" 文本块
    │
    ├── 查 ChromaDB → 检索最近5条摘要
    │   └── → 格式化为 "会话摘要" 文本块
    │
    └── → 写入 AgentState
        → 在 LLM Prompt 中置顶显示
```

### 9.6 摘要生成时机

```
每轮对话结束后:
    round_count += 1
    
    if round_count % 10 == 0:
        # 调用LLM生成摘要
        summary = llm.invoke(f"总结这10轮对话的关键信息: {recent_messages}")
        # 写入 ChromaDB
        chroma_collection.add(documents=[summary], ...)
        # 更新上下文中的摘要块
```

---

## 10. RAG 检索设计

### 10.1 目标

为子Agent（客服、导购、售后、评价）提供高质量的知识检索能力，支撑 FAQ 问答、商品推荐、政策查询等场景。

### 10.2 数据分层策略

电商数据按变更频率分为**静态**和**动态**两类，分开存储，通过映射关系关联：

```
商品 / 知识条目
    │
    ├── 静态数据（很少变）→ ChromaDB 向量化
    │   ├── 商品名、品牌、规格参数
    │   ├── 品类、标签、描述文本
    │   ├── FAQ 内容、退换货政策
    │   └── → embedding 一次写入，长期有效
    │
    ├── 动态数据（实时变）→ Redis
    │   ├── 当前价格、促销价
    │   ├── 库存数量
    │   ├── 优惠券、满减活动
    │   ├── 销量排行、评分
    │   └── → key-value 直接读写，不 embedding
    │
    └── 映射关系
        └── ChromaDB metadata.product_id ↔ Redis key "product:{product_id}"
```

**为什么这么分**：

| 维度 | 静态数据 → 向量化 | 动态数据 → Redis |
|---|---|---|
| 更新频率 | 天/年级 | 秒/分钟级 |
| 查询方式 | 语义相似度 | 精确 key 查询 |
| 价格变动时 | 无需重新 embedding | `SET product:123:price 329` 即刻生效 |
| 存储成本 | 高（embedding 占用空间） | 低（纯文本） |

### 10.3 多路召回架构（分阶段演进）

```
                                    ┌──────────────────┐
                                    │   用户 Query      │
                                    └────────┬─────────┘
                                             │
                    ┌────────────────────────┼────────────────────────┐
                    │                        │                        │
                    ▼                        ▼                        ▼
            ┌──────────────┐       ┌──────────────┐       ┌──────────────────┐
            │  向量检索      │       │  BM25 全文检索 │       │  知识图谱检索      │
            │  ChromaDB     │       │  (倒排索引)    │       │  (Neo4j / 自定义) │
            │  语义匹配      │       │  关键词精确匹配 │       │  实体关系查询      │
            └──────┬───────┘       └──────┬───────┘       └────────┬─────────┘
                   │                      │                        │
                   └──────────────────────┼────────────────────────┘
                                          │
                                          ▼
                              ┌──────────────────────┐
                              │  合并去重 & 归一化      │
                              │  RRF / 加权融合        │
                              └──────────┬───────────┘
                                          │
                                          ▼
                              ┌──────────────────────┐
                              │  Reranker 精排        │
                              │  Cross-encoder        │
                              │  → Top-5             │
                              └──────────┬───────────┘
                                          │
                                          ▼
                              ┌──────────────────────┐
                              │  动态数据填充          │
                              │  ← Redis 查价格/库存   │
                              └──────────┬───────────┘
                                          │
                                          ▼
                              ┌──────────────────────┐
                              │  最终结果 → LLM 上下文  │
                              └──────────────────────┘
```

#### 10.3.1 向量检索

- **存储**: ChromaDB `ecommerce_knowledge` collection
- **Embedding**: 当前使用 ChromaDB 内置 ONNX 模型；后续可切换到 DeepSeek Embedding 或 `BAAI/bge-small-zh-v1.5`
- **过滤**: 支持按 `category`（faq / policy / product / guide）过滤
- **返回**: `{id, content, metadata, score}`

#### 10.3.2 BM25 全文检索（Phase 2 引入）

- **用途**: 弥补向量检索对关键词匹配（商品型号、SKU、政策条款编号）的不足
- **实现**: 自定义倒排索引或引入 Elasticsearch
- **融合策略**: RRF（Reciprocal Rank Fusion），各路的 score 归一化后加权合并

```
    score = α * score_vector + (1-α) * score_bm25    # α 初始 0.7，可调
```

#### 10.3.3 Reranker 精排（Phase 3 引入）

- **用途**: 对多路召回结果做 Cross-encoder 二次排序，提升 Top-5 准确率
- **选型**: `BAAI/bge-reranker-v2-m3`（中文优化，约 1GB，可选 API 版）
- **延迟**: 仅对 Top-20~30 召回结果排序，秒级可接受

#### 10.3.4 知识图谱检索（Phase 4 引入）

- **用途**: 处理电商复杂关系查询（"支持快充的 500 元以下手机"）
- **存储**: Neo4j 或自定义图索引
- **同步**: 商品变更时通过事件驱动同步到图谱

### 10.4 Phase 演进路线

| 阶段 | 检索方式 | 引入组件 | 覆盖场景 |
|---|---|---|---|
| **Phase 1** | 纯向量检索 | ChromaDB | FAQ、简单商品查询 |
| **Phase 2** | 向量 + BM25 多路召回 | BM25 索引 | 关键词精确匹配 |
| **Phase 3** | 多路召回 + Reranker | Cross-encoder | 复杂查询，高精度需求 |
| **Phase 4** | 多路召回 + Reranker + 知识图谱 | 图数据库 | 跨品类/属性关系查询 |

### 10.5 检索 + 动态数据合并流程

```
检索 → 匹配到商品 / 知识条目
    │
    ▼
取 metadata.product_id → Redis
    │
    ├── MGET product:prod_001:price
    ├── MGET product:prod_001:stock
    ├── MGET product:prod_001:coupon
    │
    ▼
合并为完整上下文块:

【商品】
Kingston 1TB SSD NVMe M.2
品牌: Kingston | 规格: 1TB, NVMe, 读取7000MB/s
当前价格: ¥329（原价¥399）  |  库存: 仅剩2件
优惠: 满300减50
```

### 10.6 与记忆系统的关系

```
ChromaDB（同一服务，不同 Collection）
    │
    ├── Collection: ecommerce_memory
    │   ├── 用户画像事实（按 user_id 检索）
    │   └── 对话摘要（按 user_id 检索）
    │
    └── Collection: ecommerce_knowledge
        ├── FAQ / 退换货政策（语义检索）
        ├── 商品知识库（语义检索）
        └── 导购知识（语义检索）
```

两者检索方式不同：
- **记忆系统**: 按 `user_id` 精确检索 → 拼用户画像
- **RAG 系统**: 按 `query` 语义检索 → 拼相关知识

---

## 11. 鉴权设计

### 11.1 方案：JWT + RBAC

```
用户登录 → 颁发 JWT (含 role + user_id + scope)
    ↓
每次请求 → [JWT中间件] → 解析 → [RBAC] → Agent
               │                  │
           验证签名             检查权限
```

### 11.2 用户角色

| 角色 | 身份 | 权限范围 |
|---|---|---|
| buyer | 普通消费者 | 查自己的订单、退换货、咨询 |
| customer_service | 平台客服 | 查看买家信息、处理售后 |
| operator | 运营人员 | 查看数据报表、配置策略 |
| admin | 系统管理员 | 管理Agent配置、查看日志 |

### 11.3 JWT Payload

```json
{
  "user_id": "u_12345",
  "role": "buyer",
  "scope": ["order:read", "after_sale:create"],
  "exp": 1716000000
}
```

### 11.4 在 LangGraph 中的鉴权

```python
# JWT 信息注入到 AgentState.user_info
# 子Agent 根据 user_info.role 决定可执行的操作

@node
def order_agent(state):
    if state["user_info"]["role"] == "buyer":
        # 只能查自己的订单
        orders = query_orders(user_id=state["user_info"]["user_id"])
    elif state["user_info"]["role"] == "customer_service":
        # 可以查所有用户订单
        orders = query_orders(order_id=extracted_order_id)
    else:
        return {"error": "无权限"}
```

---

## 12. 意图识别系统

### 12.1 整体流程

```
用户输入
    │
    ▼
┌──────────────┐
│ Query Rewrite│  ← 补全指代、去除噪声
└──────┬───────┘
       │
       ▼
┌──────────────┐
│ 粗分类 (L1)  │  ← 3-4个大类，短Prompt
└──────┬───────┘
       │
       ├── 高置信度 (≥0.8)
       │   │
       │   ▼
       │  ┌──────────────┐
       │  │ 精细分类 (L2) │  ← 只在对应大类内选
       │  └──────┬───────┘
       │         │
       │         ▼
       │      路由到Agent
       │
       ├── 中置信度 (0.5~0.8)
       │   │
       │   ▼
       │  ┌──────────────┐
       │  │ 意图澄清      │  ← 反问用户
       │  └──────┬───────┘
       │         │
       │         ▼
       │  (用户回复后重走流程)
       │
       └── 低置信度 (<0.5)
           │
           ▼
          ┌──────────────┐
          │ 意图澄清      │  ← 反问用户
          └──────┬───────┘
                 │
           连续2次不明 → 取概率最高 + 告知用户
```

### 12.2 分层意图设计

**第一层：粗分类**

```python
L1_INTENTS = {
    "buyer": "买家服务（客服/售后/导购/评价）",
    "order": "订单相关（查询/物流/改地址）",
    "operation": "运营相关（数据/质检/风控）",
    "general": "其他/闲聊"
}
```

**第二层：精细分类**

```python
L2_INTENTS = {
    "buyer": {
        "customer_service": "客服问题 → 客服Agent",
        "after_sale": "退换货 → 售后Agent",
        "product_inquiry": "商品咨询 → 导购Agent",
        "review": "评价分析 → 评价Agent"
    },
    "order": {
        "order_query": "查订单/物流 → 订单Agent",
        "order_modify": "改地址/备注 → 订单Agent",
        "order_cancel": "取消订单 → 订单Agent"
    },
    "operation": {
        "data_analysis": "数据分析 → 数据分析Agent",
        "quality_check": "客服质检 → 质检Agent",
        "risk_control": "风控审核 → 风控Agent"
    }
}
```

### 12.3 意图澄清

**触发条件**：
1. 置信度 < 0.8
2. 落在已知边界（两个意图的模糊地带）
3. 意图明确但缺少关键参数（如查订单但没订单号）

**澄清原则**：
- 最多连续问 2 次，第 3 次走概率最高的意图
- 语气自然，不要像机器："请问您是退货退款，还是换货呢？"
- 澄清后回到意图识别，结合澄清信息再次判断

### 12.4 边界问题优化策略

| 优先级 | 策略 | 说明 |
|---|---|---|
| 1 | 合并频繁混淆的意图 | 从根本上消除边界 |
| 2 | 上下文消歧 | 结合历史消息判断 |
| 3 | 置信度 + 反问 | 兜底，避免错误路由 |
| 4 | 显式边界规则 | 处理已知模糊场景 |

---

## 13. 自纠错机制

### 13.1 三层纠错

| 层次 | 触发条件 | 行为 |
|---|---|---|
| Node 内部 | LLM 调用失败 / Tool 异常 | try-catch，最多重试 3 次 |
| Graph 边 | validate_output 判负 | 走 self_correct 分支，重走子Agent |
| Human-in-loop | 无法自动处理 | 暂停图执行，等待人工审批 |

### 13.2 validate_output 校验维度

```python
VALIDATION_RULES = [
    "是否回答了用户问题",
    "是否包含错误/矛盾信息",
    "是否需要进一步查询信息",
    "是否有幻觉（编造不存在的信息）",
    "重复轮次是否超过限制"
]
```

### 13.3 防死循环保护

```
retry_count > 3 → 强制结束，返回当前最佳回答
should_continue 循环次数 > 5 → 强制结束
clarification_count > 2 → 不再澄清，走默认路由
```

---

## 14. 时间旅行

### 14.1 实现方式

LangGraph 的 checkpointer 机制自动保存执行历史：

```python
graph = app.compile(
    checkpointer=MemorySaver()  # 或 SqliteSaver/PostgresSaver
)
```

### 14.2 电商场景用途

| 场景 | 说明 |
|---|---|
| 客服审核 | 主管回放 Agent 决策过程 |
| 用户回退 | "回到上一步" → 回退到上一个 checkpoint |
| A/B 分支探索 | 在某个节点分叉，尝试不同路径 |
| 审计合规 | 完整记录每一步决策供追溯 |

### 14.3 时间旅行流程

```
checkpoint 1: 用户说"查订单" → 意图识别
checkpoint 2: 查询订单 ORD-789
checkpoint 3: 用户说"改地址"
checkpoint 4: 修改为丰巢

时间旅行:
    → 回到 checkpoint 3
    → 查看当时的状态
    → 或从 checkpoint 3 分叉走不同路径
```

---

## 15. 思维链 vs 思维树

### 15.1 总体策略

| 层次 | 模式 | 原因 |
|---|---|---|
| **图结构层面** | 思维树（ToT）思想 | 多个Agent分支并行探索，Supervisor评估选最优 |
| **单个Agent内部** | 思维链（CoT） | 线性深入，一步步推理即可 |

### 15.2 具体应用

```
为什么用 ToT 思想在架构层？

Supervisor（根节点）
    ├── 客服Agent（分支A）→ CoT 深度推理
    ├── 订单Agent（分支B）→ CoT 深度推理
    ├── 售后Agent（分支C）→ CoT 深度推理
    └── ...

多Agent天然形成树状结构，不需要在单次LLM调用中
实现复杂的 ToT 提示词。
```

---

## 16. MCP 集成

### 16.1 定位

MCP 在项目中作为**子Agent 的工具层标准化协议**，不是 Agent 间通信协议。

### 16.2 架构

```
子Agent（客服/订单等）
    │ 通过 MCP 协议调用工具
    ▼
┌──────────────────────────┐
│    MCP Client             │
│    (langchain-mcp-adapters)│
└──────┬───────┬───────┬───┘
       │       │       │
┌──────▼┐ ┌───▼───┐ ┌▼────────┐
│ 订单   │ │ 知识库 │ │ 商品搜索 │
│MCP服务 │ │MCP服务 │ │MCP服务  │
└───────┘ └───────┘ └─────────┘
```

### 16.3 引入时机

| 阶段 | 是否用 MCP | 数据来源 |
|---|---|---|
| Phase 1 | ❌ 推荐不加 | Mock 数据 |
| Phase 2-3 | ✅ 可考虑 | 对接真实服务时引入 |
| Phase 4 | ✅ 推荐 | 多数据源需要标准化 |

---

## 17. 多模态交互设计

### 17.1 设计目标

在现有纯文本对话基础上，逐步引入语音和视觉模态，让电商助手的交互更自然、高效。

```
Phase 1 ─── Text-in / Text-out（当前）
   │       用户打字 → Agent 回复文字
   │
Phase 2 ─── Voice-in / Voice-out
   │       用户语音 → ASR → Agent → TTS → 语音播放
   │       WebRTC 负责音视频传输
   │
Phase 3 ─── Voice-in / Audio+Visual-out
   │       语音对话 + 数字人形象（Live2D / 2D真人）
   │       TTS 驱动口型同步
   │
Phase 4 ─── Multimodal-in / Multimodal-out（可选）
           用户发图片/截图 → Agent 理解图像上下文
           商品展示、物流单识别、售后凭证审核
```

### 17.2 整体数据流

```
用户
  │
  ├── [文字] ──→ HTTP/WS ──→ AgentState.messages ──→ Agent Pipeline ──→ text ──→ 用户看到
  │
  ├── [语音] ──→ WebRTC ──→ VAD(断句) ──→ ASR ──→ text ──────┤
  │                                                           │
  │                              ┌─────────────────────────────┘
  │                              ▼
  │                        Agent Pipeline（不变）
  │                              │
  │                              ▼
  │                            text ──→ TTS ──→ WebRTC ──→ 用户听到
  │                                       │
  │                                       └──→ 数字人渲染 → 用户看到
  │
  └── [图片] ──→ HTTP/WS ──→ 多模态LLM ──→ text ──────┤（Phase 4）
                        （图片理解）                      │
                                                         ▼
                                                  回复用户
```

**核心原则：语音/图片最终都转成 text 喂给现有的 Agent Pipeline，Agent 不直接处理音视频流。**

### 17.3 WebRTC 信令与连接

用户从浏览器发起语音通话，前端与后端通过 WebSocket 交换 SDP，建立 PeerConnection。

```

  浏览器                          FastAPI                          ASR/TTS 服务
    │                              │                                  │
    │  WS connect /ws/voice        │                                  │
    │─────────────────────────────▶│                                  │
    │                              │                                  │
    │  offer SDP                   │                                  │
    │─────────────────────────────▶│                                  │
    │                              │  作为 PeerConnection 端点         │
    │  answer SDP                  │                                  │
    │◀─────────────────────────────│                                  │
    │                              │                                  │
    │  ICE candidates              │                                  │
    │◀═════════════════════════════▶                                  │
    │                              │                                  │
    │  ▶ 用户说话                  │                                  │
    │  audio stream ──────────────▶│  PCM/Opus                        │
    │                              │  ──→ VAD 检测语音段              │
    │                              │  ──→ ASR 转文字                  │
    │                              │  ──→ Agent Pipeline              │
    │                              │  ──→ TTS 合成语音                │
    │  ◀── audio stream ──────────│  ──→ WebRTC 推流                  │
    │  ◀── 听到回复               │                                  │
```

**关键设计决策**：服务端作为 WebRTC 端点，不走中间媒体服务器转发的路线。这样延迟最低，架构最简单，WebRTC 连接数少（1:1 对话场景不需要 SFU/MCU）。

### 17.4 语音链路组件详细设计

#### VAD（语音活动检测）

```
音频流 → [VAD] → 检测到语音开始 → 缓冲音频 → 检测到语音结束 → 送 ASR
                         │                        │
                     静音超时(500ms)         最短语音段(200ms)
                     则结束当前段            丢弃过短片段
```

- 选型：`webrtcvad`（Python 版 WebRTC VAD，轻量无依赖）
- 模式：Aggressive（激进过滤背景噪声）
- 输出：检测到的一句话音频片段

#### ASR（语音转文字）

| 选型 | 中文效果 | 延迟 | 成本 | 推荐场景 |
|---|---|---|---|---|
| **阿里云语音识别** | ✅ 好 | 实时（句级别） | 免费额度 2 万小时/年 | Phase 2 首选 |
| **腾讯云语音识别** | ✅ 好 | 实时 | 免费额度 1 万小时/年 | 备选 |
| **Whisper API (OpenAI)** | ⚠️ 中文一般 | 非实时（整段） | $0.006/分钟 | 不推荐中文场景 |
| **Whisper 本地 (large-v3)** | ✅ 好 | GPU 实时 / CPU 慢 | 免费（需 GPU） | 离线/自托管 |
| **FunASR (阿里巴巴开源)** | ✅ 最优 | 实时（流式） | 免费（需 GPU） | 自托管最优选 |

**推荐：Phase 2 用阿里云语音识别（实时接口）**，零成本起步，中文识别率高，支持流式输出。

#### TTS（语音合成）

| 选型 | 中文效果 | 延迟 | 成本 | 推荐场景 |
|---|---|---|---|---|
| **阿里云 CosyTTS** | ✅ 好 | 低 | 免费额度 100 万字符/月 | Phase 2 首选 |
| **Edge TTS (微软)** | ✅ 好 | 低 | 免费 | 零成本，无需 API Key |
| **CosyVoice (阿里开源)** | ✅ 优秀 | 中（需 GPU） | 免费 | 自托管，可定制音色 |
| **ChatTTS (开源)** | ✅ 好 | 中（需 GPU） | 免费 | 对话风格自然 |
| **火山引擎 TTS** | ✅ 好 | 低 | 按量计费 | 备选 |

**推荐：Phase 2 用 Edge TTS**，零成本、低延迟、中文质量好，不需要注册 API Key。

#### 与 Agent 状态机的衔接

```
ASR 输出文本
    │
    ▼
┌──────────────────────────────────────┐
│  语音桥接层（VoiceBridge）            │
│                                      │
│  1. 接收 ASR 文本流（可能是中间结果） │
│  2. 等待 VAD 确认句子结束            │
│  3. 取最终识别文本                    │
│  4. 构造 {"role": "user",            │
│         "content": ASR_text,          │
│         "modality": "voice"}          │
│  5. 塞入 AgentState.messages          │
│  6. 触发 Agent Pipeline 执行          │
└──────────────────────────────────────┘
    │
    ▼
Agent Pipeline（完全不变）
    │
    ▼
Agent 回复文本
    │
    ▼
┌──────────────────────────────────────┐
│  TTS 桥接层                            │
│                                      │
│  1. 取 Agent 回复文本                 │
│  2. 送 TTS 合成                       │
│  3. 流式推送到 WebRTC                 │
│  4. 前端播放                          │
└──────────────────────────────────────┘
```

**关键设计**：VoiceBridge 模块让 Agent Pipeline 对输入模态无感知。无论用户打字还是语音，Agent 看到的都是 `messages` 列表里的一条 text message。

### 17.5 数字人集成方案

| 方案 | 形象质量 | 嘴型同步 | 延迟 | 成本 | 复杂度 |
|---|---|---|---|---|---|
| **不接入（纯语音）** | 无形象 | - | 最低 | 零 | 零 |
| **Live2D 卡通形象 + OOP** | 卡通风格 | 口型开合 | 低 | 画师费用 | 中 |
| **腾讯云数智人** | 2D 真人 | 自动驱动 | 低 | 按分钟计费 | 低（API级） |
| **阿里云数字人** | 2D 真人 | 自动驱动 | 低 | 按分钟计费 | 低（API级） |
| **SadTalker (开源)** | 生成式 | 自动驱动 | 高（需GPU） | 免费 | 高 |

**推荐 Phase 3 接入 Live2D 方案**：画师定制一个电商客服 IP 形象，接收 TTS 音频做口型开合动画。成本控制在几千块，没有 API 持续费用，延迟最低。

### 17.6 多模态 Phase 实施计划

| Phase | 模态 | 新增组件 | 新增依赖 |
|---|---|---|---|
| **Phase 1**（当前） | 纯文字 | - | - |
| **Phase 2** | 语音对话 | WebRTC 信令、ASR、TTS、VAD | `webrtcvad`、阿里云/Edge TTS SDK |
| **Phase 3** | 语音 + 数字人 | Live2D 渲染、口型驱动 | 前端 Live2D SDK |
| **Phase 4**（可选） | 图片理解 | 多模态 LLM 接口、图片上传 | 支持图片的 LLM（gpt-4o / 阿里 qwen-vl） |

### 17.7 目录结构

```
app/
├── audio/                    # Phase 2 新增
│   ├── __init__.py
│   ├── vad.py               # 语音活动检测
│   ├── asr.py               # 语音识别（阿里云/Edge）
│   └── tts.py               # 语音合成（Edge TTS / 阿里云）
│
├── api/
│   └── voice.py             # Phase 2 新增：WebRTC 信令 + 语音流
│
└── graph/
    └── nodes/
        └── voice_bridge.py  # Phase 2 新增：ASR→AgentState 桥接

前端/
├── src/
│   ├── voice/
│   │   ├── WebRTCManager.ts    # WebRTC 连接管理
│   │   ├── AudioRecorder.ts    # 录音 + VAD 控制
│   │   └── AudioPlayer.ts      # 播放 TTS 音频流
│   └── avatar/                 # Phase 3 新增
│       └── Live2DManager.ts    # Live2D 渲染 + 口型
```

### 17.8 延迟预算

语音对话的端到端延迟需要控制在可接受范围内：

```
用户说完 → VAD(100ms) → ASR(200ms) → Agent(500~2000ms) → TTS(200ms) → WebRTC(50ms) → 用户听到
                                                                                  
合计: 约 1~2.5 秒（不含 Agent LLM 推理时间）
```

**优化策略**：
- ASR 流式返回中间结果，前端可以先显示"正在识别..."，减少用户等待焦虑
- Agent 流式输出（SSE），TTS 可以边接收边合成（chunk-level TTS），不需要等完整回复
- VAD 检测到用户停顿时（500ms 静音）立即切句，不等完整长句

---

## 18. 硬编码原则

### 17.1 核心原则

| 应该硬编码（流程保稳定） | 应该可配置（内容保灵活） |
|---|---|
| 图结构的节点连接关系 | Agent 的系统提示词 |
| 核心算法逻辑（ReAct 循环） | 工具列表 |
| 数据模型（AgentState） | 路由规则 |
| 100% 不会变的事 | 外部 API 地址、密钥 |
| | 超时时间、重试次数 |

### 17.2 具体示例

```python
# ✅ 硬编码：图结构
builder.add_edge("check_memory", "intent_router")
builder.add_node("customer_service_agent", ...)

# ❌ 硬编码：提示词内容（应配置化）
system_prompt = "你是客服，叫小蜜，语气要热情"

# ✅ 可配置
with open("prompts/cs_agent.md") as f:
    system_prompt = f.read()

# 或从数据库加载
system_prompt = load_from_db("agent_prompts.customer_service")
```

---

## 19. Prompt Engineering 设计原则

### 19.1 各节点 PE 重点

| 节点 | PE 重点 |
|---|---|
| query_rewriter | 补全规则 + 指代消解 + 输出约束 |
| intent_router | 意图边界定义 + Few-shot 示例 + JSON 输出约束 |
| 客服Agent | 角色设定 + 工具调用格式 + 安全边界 |
| 订单Agent | 数据准确优先 + 不确定不编造 |
| 摘要生成 | 信息完整性 + 关键事实保留 |

### 19.2 PE 通用原则

```
✅ 要做的：
  - 明确边界（什么属于什么不属于）
  - 给出示例（Few-shot）
  - 约束输出格式（JSON Only）
  - 定义兜底规则

❌ 不要做的：
  - 平铺过多意图（超过7±2个）
  - 模糊描述
  - 允许自由输出格式
  - 一次提示词塞太多任务
```

### 19.3 PE 的配置化

提示词内容从外部加载，不硬编码在代码里：

```
prompts/
├── system/
│   ├── customer_service_agent.md
│   ├── order_agent.md
│   └── supervisor_router.md
├── templates/
│   ├── intent_recognition.md
│   └── summary_generation.md
└── few_shot/
    ├── intent_examples.json
    └── clarification_examples.json
```

---

## 附录

### A. 对话轮次定义

```
1轮 = 1条 user message + 1条 assistant response
短期记忆滑动窗口 = 最近 5 轮（10条消息）
摘要触发 = 每 10 轮
```

### B. 目录结构建议

```
ecommerce-agent/
├── app/
│   ├── api/              # FastAPI 路由
│   │   ├── chat.py       # WebSocket 聊天
│   │   └── auth.py       # 登录/注册
│   ├── graph/            # LangGraph 图定义
│   │   ├── state.py      # AgentState
│   │   ├── nodes/        # 各节点实现
│   │   │   ├── supervisor.py
│   │   │   ├── agents/
│   │   │   │   ├── customer_service.py
│   │   │   │   └── order.py
│   │   │   └── memory.py
│   │   ├── edges.py      # 条件边
│   │   └── graph.py      # 图组装
│   ├── memory/           # 记忆系统
│   │   ├── redis_client.py
│   │   └── chroma_client.py
│   ├── auth/             # 鉴权
│   ├── tools/            # 工具函数
│   └── config/           # 配置
├── prompts/              # 提示词文件
├── tests/
├── docker-compose.yml    # Redis + ChromaDB
└── requirements.txt
```
