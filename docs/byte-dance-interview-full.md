# 字节跳动 AI Agent 二面 — 完整参考答案

> 基于项目源码分析 + 一线 Agent 工程实践整理。
> 回答策略：先说结论 → 展开关键点 → 结合项目佐证 → 可选"可以改进"收尾。

---

## 第一部分：基础 & 项目深挖

### Q1: 介绍一下你做过的 Agent 项目整体流程是什么？

**一句话：** 这是一个基于 LangGraph 的电商多 Agent 协作系统，13 个 Agent 覆盖买家侧 + 平台运营侧，采用 Supervisor + 子 Agent 的主从架构。

**整体流程（背下来）：**

```
用户输入 → check_memory(L2 Redis + L3 ChromaDB 加载记忆)
        → intent_router(改写 + L1/L2 分层意图识别 + 路由)
        → 子 Agent(create_react_agent + tools + ReAct 循环)
        → escalation_check(业务规则升级检测 → 人工客服)
        → validate_output(L1 规则校验 + L2 异步 LLM 校验)
        → self_correct(校验失败重试，最多 1 次)
        → update_memory(持久化到 Redis + ChromaDB)
        → END → 返回用户
```

**为什么这么拆：**

| 环节 | 为什么独立成节点 |
|------|----------------|
| check_memory | 与业务逻辑分离，记忆层替换（Redis→MySQL）不影响其他节点 |
| intent_router | 路由是瓶颈也是关键点，独立后可单独升级/兜底 |
| escalation_check | 规则引擎，高频变动但代码不变（改规则配置即可） |
| validate_output | 校验是质量门禁，独立后可做 A/B 测试不同校验策略 |
| self_correct | 纠错逻辑独立后，可以限制重试次数、记录告警、不影响主流程 |

**哪些是确定性 Workflow，哪些是 LLM 决策：**

| 节点 | 类型 | 原因 |
|------|------|------|
| check_memory | 确定性 | 查 Redis + ChromaDB，纯 IO，无 LLM 调用 |
| intent_router | LLM 决策 | 改写 + 分类需要语义理解 |
| 子 Agent | LLM 决策 | ReAct：Thought → Action → Observation 循环 |
| escalation_check | 确定性 | 正则 + 规则匹配，微秒级 |
| validate_output | 确定性(L1) + LLM(L2) | L1 规则校验 5ms，L2 异步语义校验不阻塞 |
| self_correct | 确定性 | retry_count 计数，追加 feedback，重走 Agent |
| update_memory | 确定性 | 写入 Redis + ChromaDB，异步摘要生成 |

**重要原则：** 用确定性节点兜底 LLM 的不确定性。escalation_check 是规则引擎，validate_output 是规则校验——它们不依赖 LLM，保证核心流程可控。

**失败分支和重试机制（三层）：**

```
Node 内部：LLM 调用 try-catch，最多重试 3 次（LangGraph 自动）
Graph 边：validate_output 失败 → self_correct → 回到 Agent 重试（最多 1 次）
Human-in-loop：escalation_check 触发 → human_handoff 中断 → 等待人工
```

**防死循环保护（面试重点）：**
```python
retry_count > 2 → 强制结束，放行到 update_memory
clarification_count > 2 → 不再澄清，走默认路由
```

**状态保存和恢复（LangGraph checkpointer + interrupt）：**

```python
# 保存：MemorySaver 自动记录每个检查点
graph = builder.compile(checkpointer=MemorySaver())

# 恢复：interrupt() 挂起图，Command(resume=value) 恢复
resume_value = interrupt({"type": "human_handoff", ...})
# Command(resume="approved") 恢复执行
```

**可以不背细节但必须说清楚：** 每次节点执行完自动保存状态（checkpoint），interrupt 挂起时整个图冻结，外部系统处理后通过 resume 恢复——这是 LangGraph 的核心价值。

**多 Agent 分工、通信和终止：**

- **分工：** 意图驱动路由。intent_router 识别意图 → 路由到特定 Agent。每个 Agent 只处理自己领域的问题，边界在 system.md 中定义。
- **通信：** 通过共享的 AgentState 通信。子 Agent 读不到"其他 Agent 的私有状态"，但可以读写 messages、key_entities 等公共字段。
- **回抛机制：** 子 Agent 判断不是自己的问题 → 设置 hand_off → 回到 intent_router 重新路由（代码中通过 should_continue 实现）。
- **终止条件：** 验证通过 + 无需升级 → update_memory → END。防死循环有 retry_count 硬上限。

**避免多 Agent 相互扯皮或死循环：**

1. **路由硬约束：** intent_router 一次路由决定，不反复重路由
2. **回抛有限：** 最多回抛 1 次（should_continue 逻辑中约束）
3. **全局 retry_count：** 整个图共享，超过上限强制放行
4. **路径等级：** Fast 路径根本不走校验，杜绝循环可能

---

### Q2: 你怎么设计 Tool Calling？

**Tool 的输入输出 schema 怎么定义：**

使用 LangChain 的 `@tool` 装饰器 + type hints 自动生成 schema：

```python
from langchain_core.tools import tool

@tool
def query_order(order_id: str) -> str:
    """根据订单号查询订单状态和物流信息"""
    # type hint + docstring = OpenAI function calling schema
    ...

@tool
def modify_address(order_id: str, new_address: str) -> str:
    """修改订单的收货地址"""
    ...
```

关键设计：
- **函数名 = tool name**：LLM 通过名字识别工具
- **docstring = tool description**：LLM 理解工具用途的关键
- **参数 type hint + 有意义的参数名**：LLM 知道需要传什么参数
- **返回统一为 str**：简化 LLM 解析，格式化信息都塞进字符串

每个 Agent 的 tool 列表在 `app/agents/{name}/tools.py` 中定义：

```python
AGENT_TOOLS = [query_order, modify_address, ...]
```

**工具调用失败怎么处理：**

三层容错：

```
LLM 调用工具 → 工具抛出异常 → try-catch 捕获
                              → 返回友好错误信息给 LLM
                              → LLM 据此决定重试或换工具

示例：
def query_order(order_id: str) -> str:
    try:
        order = db.get_order(order_id)
        return f"订单 {order_id} 状态：{order.status}"
    except Exception as e:
        return f"查询订单失败：{str(e)}"
```

如果工具连续失败，LangGraph 的 Agent 会在 ReAct 循环中自动重试（最多 3 次）。超过后由 validate_output 节点检测到"回答含错误标记"并触发 self_correct。

**工具参数错误怎么兜底：**

- **参数校验前置：** 工具函数入口做参数合法性检查
- **LLM 自愈：** 参数错误时给 LLM 明确的错误反馈，让它重新生成参数
- **兜底消息：** "查询不到相关信息，请确认订单号是否正确"

```python
def modify_address(order_id: str, new_address: str) -> str:
    if len(new_address) < 5:
        return "地址太短，请提供完整的收货地址"
    if len(new_address) > 200:
        return "地址过长，请精简"
    # 正常处理
```

**如何防止模型调用危险工具：**

当前是 Demo 阶段采取**软约束**：

1. **不在工具列表中暴露敏感操作**：真正的高危操作（退款、删单等）不走 Tool，而是通过 escalation_check 转人工
2. **system.md 约束**：在每个 Agent 的 system prompt 中明确"涉及修改操作必须先和用户确认"
3. **Path 等级管控**：敏感操作（退货、退款）走 Full path，会经过 validate_output + self_correct 双重校验

生产环境需要加的是：
- **工具层权限校验**：`query_order(order_id, user_id)` 内部校验当前用户是否有权访问
- **二次确认机制**：修改类工具返回确认信息，非直接执行
- **审计日志**：所有 tool call 已被 trace 系统记录

**Tool 是直接暴露给模型，还是通过服务端做分发：**

目前是**直接绑定到 Agent**：

```python
subgraph = create_react_agent(
    model=llm,
    tools=patched_tools,  # 工具直接绑到 LLM
    prompt=base_prompt,
)
```

这其实是一个可优化的点。生产环境应该引入**工具网关**：

```
当前（直接暴露）：LLM → tool_a / tool_b / tool_c
生产环境（网关）：LLM → 工具网关 → 鉴权 → 限流 → 路由 → tool
```

工具网关的作用：
- 鉴权：判断当前用户是否有权限调这个工具
- 限流：防止用户刷接口（如每分钟最多取消 3 个订单）
- 路由：根据环境/配置决定调哪个后端服务
- 审计：统一记录 tool call 日志

**如何判断是 Prompt 问题还是模型能力问题：**

方法论：
1. **替换模型测试**：同一个 prompt 换更强的模型（如 GPT-4o → o1），如果表现提升 → 原模型能力不足
2. **简化 prompt 测试**：将 prompt 缩减到最简形式，如果表现没变 → prompt 不是瓶颈
3. **Few-shot 测试**：在 prompt 中加入 3-5 个示例，如果表现提升 → 原 prompt 边界定义不清晰
4. **反转测试**：把指令反过来写，看模型是否跟着反转 → 判断模型是否真正理解了指令

具体到这个项目：我们选择 GPT-4o 作为基座，prompt 设计遵循"明确边界 + Few-shot 示例 + 输出格式约束"三条原则。在 intent_router 节点，如果置信度持续偏低，我们会优先排查 L1/L2 分类的边界描述是否清晰。

---

### Q3: 项目中有没有遇到模型不听指令？

**具体的 bad case：**

Case 1：**意图识别边界模糊**
- 现象：用户说"我要退了这个订单"，模型有时分类为 `return_goods`（售后），有时分类为 `order_cancel`（订单）
- 根因：用户意图本身是模糊的——"退了"在不同上下文可以指退货或取消订单
- 定位：通过 trace 系统查看多次请求的 intent 和 confidence，发现分类分布接近 50/50

Case 2：**工具调用参数错误**
- 现象：用户在对话中提到"帮我查订单 123"，Agent 把"123"作为 order_id 传入，但实际订单号格式是 "ORD-123"
- 根因：模型没有区分"用户说的自然语言 ID"和"系统要求的规范 ID"

Case 3：**拒绝回答应该能回答的问题**
- 现象：Agent 有时会说"作为 AI 助手我无法查询订单"，但工具列表中有 query_order 工具
- 根因：system prompt 中的安全约束过强，导致模型过度保守

**怎么定位：**

主要通过 **trace 系统**（全流程白盒追踪）：

```python
# trace 记录每个环节
trace.tool_call(agent_name, tool_name, params)  # 工具调用入参
trace.tool_result(agent_name, tool_name, result, duration)  # 工具返回
trace.intent(query, rewritten, l1, l2, conf, agent, path)  # 意图识别
```

每条 trace 通过 SSE 实时推送到前端，可以在 DevTools 中看到完整的意图识别 → 路由 → 工具调用 → 回答生成的链式记录。定位 bad case 的标准姿势：

1. 看 intent_router 的 trace → 意图和置信度对不对
2. 看 tool_call 的 trace → 工具和参数对不对
3. 看 agent_output 的 trace → 最终回答质量

**通过什么方式解决：**

| Bad Case | 解决方式 |
|----------|---------|
| 意图模糊 | 合并频繁混淆的意图（L2 分类从 70+ 精简），增加置信度反问机制 |
| 参数错误 | 在工具函数内部增加参数校验 + 友好错误提示，让 LLM 自愈 |
| 过度保守 | 调整 system.md 中的安全约束措辞，从"不要做"改为"确定用户身份后可以做" |

**解决后有没有评测数据证明有效：**

目前没有正式的评测集，这是一个**可改进点**。应该建立：
- **回归测试集**：100 条典型用户 query + 期望的 intent + 期望的工具调用
- **每次 Prompt/模型变更后跑回归**：统计 intent 准确率、工具调用正确率
- **A/B 对比**：新 Prompt vs 旧 Prompt 的 bad case 通过率

**反思结果会不会污染上下文：**

会的。self_correct 的实现是向 messages 追加一条 SystemMessage：

```python
def self_correct(state: AgentState) -> dict:
    feedback = state.get("validation_reason", "回答质量不合格")
    messages.append(SystemMessage(
        content=f"上轮回答校验不通过：{feedback}\n请重新回答，确保信息准确完整。"
    ))
    return {"messages": messages, "retry_count": retry_count + 1}
```

这条 SystemMessage 会永久留在 messages 列表中。如果后续轮次 LLM 回溯到这条消息，可能产生误解。

**解决方案**：
- 当前做法：self_correct 后的新一轮回答如果不触发新的校验失败，这条 feedback 就不会影响后续
- 可以改进：在 self_correct 成功后，从 messages 中移除 feedback 消息（但 LangGraph 的 checkpointer 会让状态变更复杂）

更好的做法是：**不污染 messages，用单独的 state 字段传递反馈**。但当前 design 为了利用 ReAct 中的历史消息推理，选择了简单追加。

---

### Q4: Claude Code 的 Memory 机制你了解吗？

**为什么分层记忆：**

分层记忆的核心动机是**性能与持久化的平衡**：

```
L1（内存）   → 微秒级，请求内有效
L2（Redis）  → 毫秒级，跨轮/跨请求有效，TTL 自动过期
L3（Chroma） → 百毫秒级（含 embedding），跨会话有效，永久存储
```

项目中对应：

```
L1: AgentState.messages            → 当前请求内所有节点共享
L2: Redis Hash + List              → 会话上下文 + 滑动窗口消息，24h TTL
L3: ChromaDB Collection            → 用户画像事实 + 对话摘要，永久
```

**项目级规则、用户偏好、会话上下文怎么隔离：**

| 维度 | 存储位置 | 隔离方式 | 检索方式 |
|------|---------|---------|---------|
| 项目级规则（system prompt） | `app/agents/{name}/system.md` | 文件系统 | 启动时加载，LRU 缓存 |
| 用户偏好/画像 | ChromaDB `ecommerce_memory` + `user_id` 字段 | `where={"user_id": user_id}` | 精确检索 |
| 会话上下文 | Redis `session:{session_id}` | session_id 前缀隔离 | key 精确查找 |
| 知识库 | ChromaDB `ecommerce_knowledge` | 独立 Collection | 语义检索 |

关键原则：**用户画像按 user_id 精确检索（不是语义），知识库按 query 语义检索。** 两者在同一 ChromaDB 服务但分 Collection。

**上下文过长时性能下降怎么处理：**

三层缓解策略：

1. **滑动窗口**：messages 只保留最近 2-5 轮（5 轮 = 10 条消息），超出丢弃
2. **摘要压缩**：每 10 轮生成一次 LLM 摘要，存 ChromaDB，替代原始消息
3. **置顶设计**：上下文窗口结构化为"系统提示 → 用户画像 → 会话摘要 → 最近对话 → 当前请求"，画像和摘要是压缩后的文本块，不随轮次增长

```python
# 滑动窗口实现
MAX_MESSAGES = 6  # 3 轮（user + assistant）= 6 条
# LPUSH + LTRIM 维护
pipe.lpush(key, msg)
pipe.ltrim(key, 0, MAX_MESSAGES - 1)
```

---

### Q5: 你的 RAG 做过哪些优化？

**为什么要加 Reranker：**

多路召回（BM25 + Vector）本身无法判断 query-doc 的语义相关性——它们只能各自打分，分数不可比。Reranker（Cross-encoder）对 query 和 doc 做联合编码，给出绝对相关性分数。

没有 Reranker 的问题：Top-8 里可能混入"关键词匹配但语义不相关"的结果，LLM 被误导。

Reranker 的定位是**精排阶段，只对 Top-30 候选排序**，不是召回阶段，所以延迟可控（秒级以内）。

**Recall@K 和 Precision@K 怎么取舍：**

回答框架：**不同阶段关注不同指标。**

| 阶段 | 关注指标 | 策略 |
|------|---------|------|
| 召回（BM25 + Vector） | Recall@30 | 多路召回，宁可多候选 |
| 精排（Reranker） | Precision@8 | Cross-encoder 提纯 |
| 引用（citable 标记） | Precision 兜底 | 低于阈值标记为不可引用 |

核心取舍：
- 召回阶段要 Recall（漏掉就彻底没了），所以 BM25 和 Vector 各取 30，合并去重
- 精排阶段要 Precision，所以 Reranker 从 60 个候选中挑 Top-8
- 引用阶段进一步过滤：citable 标记低于 0.3 的不可引用

**Top-K 怎么动态调整：**

目前是静态的（Top-K=8），可以改进的方向：

- **根据意图类型调整**：FAQ 类取 Top-3 就够，商品对比可能需要 Top-10
- **根据 query 长度调整**：长 query 包含更多信息，可以降低 K 值
- **根据 Reranker 分数分布调整**：如果 Top-8 的最低分仍高于阈值，可以增加 K

目前没做动态调整，因为静态 Top-8 在测试集上已足够。属于"不过度设计"。

**如果 BM25 已经很好，向量检索还有必要吗？**

有必要。BM25 和向量检索解决的问题不同：

| 维度 | BM25 | 向量检索 |
|------|------|---------|
| 精确匹配 | ✅ "SKU-12345" 精确命中 | ❌ "SKU-12345" 可能匹配到"类似 SKU" |
| 同义词 | ❌ "退款" 搜不到 "退货" | ✅ "退款" → "退货" 语义相似 |
| 短 query | ❌ "手机" 命中太多 | ✅ "手机" 能区分"手机壳"和"手机" |
| 专有名词 | ✅ 商品型号、政策条款编号 | ❌ 对专有名词不敏感 |

实际上 BM25 和向量检索是**互补关系**，不是替代关系。电商场景中两种 query 都很常见：
- "iPhone 15 Pro Max 256G 多少钱" → BM25 精确匹配商品名更准
- "推荐一款适合学生的手机" → 向量检索语义匹配更准

所以设计是多路召回（各取 Top-30）→ 合并去重 → Reranker 精排。不是二选一。

---

### Q6: Agentic RAG 和传统 RAG 有什么区别？

传统 RAG 是一个"检索-生成"流水线：
```
Query → 检索 → Retrieve → 生成 → Answer
```

Agentic RAG 是**把检索变成 Agent 的一个工具**，Agent 自主决定：
- **要不要检索**：简单问答可能不需要检索
- **检索什么**：选关键词、改写 query、按分类过滤
- **检索几次**：一次不够可以多轮检索
- **检索失败怎么办**：换关键词、换分类、告诉用户找不到

两者的核心区别：

| 维度 | 传统 RAG | Agentic RAG |
|------|---------|-------------|
| 检索时机 | 固定：每次 query 都检索 | 灵活：Agent 需要时才检索 |
| 检索方式 | 一次检索 | 可以多轮、多策略检索 |
| 失败处理 | 返回空或报错 | Agent 尝试不同 query/分类重新检索 |
| 上下文融合 | 简单拼接 | Agent 主动判断哪些信息有用 |
| 可控性 | 流程固定，可预测 | 灵活但可能不确定 |

**Query Rewrite 是否算 Agentic：**

算，但只是"弱 Agentic"。Query Rewrite 是 Agentic RAG 的第一步——让 LLM 改写用户 query 以提升检索效果。但如果只有这一个环节，还称不上完整的 Agentic RAG。

项目中 intent_router 节点同时做两件事：改写 query + 分类意图。改写后的 query 用于 RAG 检索——这确实是一个 Agentic 元素，但真正的 Agentic RAG 还应该让 Agent 自己决定检索策略、处理检索失败等。

**多轮检索如何设计：**

设计思路：**如果第一轮检索结果不够好，Agent 可以主动改换策略重新检索。**

```
Agent 收到 query
  → 第一次检索（用原始 query）
  → 结果不够好（Agent 判断）
    → 简化 query 重新检索
    → 或拆解成子 query 分次检索
    → 或多路检索合并结果
  → 结果好
    → 基于检索结果生成回答
```

当前项目中使用的是**"一次检索 + ReAct 循环"**的简单方案：RAG context 在 Agent 执行前集中注入。如果要实现真正的多轮检索，需要在 Agent 的 tool 列表中增加 search_knowledge 工具，让 Agent 在 ReAct 循环中自主多次调用。

**检索失败后 Agent 应该怎么调整策略：**

```
检索失败（返回空/低质量）
  → Agent 尝试以下策略：
    1. 改写 query 重新检索（用同义词/简化版）
    2. 切换分类重新检索（如从 FAQ 切换到 Policy）
    3. 减少 top_k 提高精度
    4. 结合对话历史推断答案
  → 全部尝试后仍失败 → 告知用户"没有找到相关信息，建议联系人工客服"
```

**Agentic RAG 的成本和稳定性问题怎么控制：**

成本控制：
- **限制最大检索轮次**：最多重试 2 次，超过就走兜底
- **分级调用**：简单 query 用 GPT-4o mini 做改写/判断，复杂 query 用 GPT-4o
- **缓存高频 query**：相同或相似 query 命中缓存就不走检索

稳定性控制：
- **兜底回答模板**：检索全部失败时，用固定模板回答，不让 LLM 自由发挥
- **Fallback 路径**：Reranker 不可用时降级为 RRF 融合（无需 API Key）
- **citable 标记**：低分结果标记为不可引用，防止 LLM 基于不相关信息编造答案

---

### Q7: 你用过哪些 Agent 框架？

**LangGraph 和 LangChain 的区别是什么：**

| 维度 | LangChain | LangGraph |
|------|-----------|-----------|
| 核心抽象 | Chain（链式调用） | Graph（有向图） |
| 状态管理 | 外部传递 | 内部共享的 State（TypedDict） |
| 控制流 | 线性（sequential）/ 分支 | 任意图结构（循环、条件、并行） |
| 中断/恢复 | 不支持原生 | interrupt/resume 原生支持 |
| 时间旅行 | 不支持 | Checkpointer 原生支持 |
| 适用场景 | 简单 RAG、QA 链 | 多步骤、多 Agent、需要状态管理的复杂场景 |

一句话：**LangChain 是线性链，LangGraph 是状态机。** 这个项目需求（多 Agent 协作、可中断、可回溯）天然适合 LangGraph。

**LangGraph 里的 State、Node、Edge 分别解决什么问题：**

```
State  → 数据总线：所有节点共享一个 TypedDict，解决"数据怎么传"
Node   → 计算单元：每个 Node 读写 State，解决"事情谁做"
Edge   → 控制流：普通边（顺序）+ 条件边（分支）+ 汇聚边（多→一），解决"流程怎么走"
```

项目中的具体对应：

```python
# State：全局数据定义
class AgentState(TypedDict):
    messages: list          # 对话
    intent: str | None      # 意图
    retry_count: int        # 控制
    ...

# Node：每个功能独立模块
builder.add_node("intent_router", intent_router)
builder.add_node("order_agent", order_agent)

# Edge：控制流
builder.add_conditional_edges("intent_router", route_from_intent, {...})
```

**为什么选择 LangGraph，而不是 AutoGen、CrewAI 或手写状态机：**

| 框架 | 优点 | 缺点 | 本项目为什么不选 |
|------|------|------|----------------|
| AutoGen | 多 Agent 对话式协作 | 状态管理弱，不适合确定性流程 | 我们的场景需要确定性 Workflow + LLM 决策混合，AutoGen 偏纯 Agent 对话 |
| CrewAI | 角色分工明确，上手快 | 灵活性差，定制困难 | 项目需要自定义路由逻辑 + 校验逻辑，CrewAI 的抽象太高层 |
| 手写状态机 | 完全控制 | 需要自己实现 checkpointer、interrupt、检查点 | 重复造轮子，LangGraph 已经提供了这些基建 |
| **LangGraph** | **状态机 + checkpointer + interrupt 原生支持** | 学习曲线 | 最匹配：需要的状态管理、可中断、可回溯 LangGraph 全有 |

核心决策依据：**我们需要确定性 Workflow（escalation_check、validate_output、update_memory）和 LLM 决策（intent_router、子 Agent）混合执行**。LangGraph 的 Graph 模型天然支持这种混合模式，而 AutoGen 偏纯 Agent 对话，CrewAI 的 Pipeline 太死板。

**框架能力不满足时你怎么扩展：**

三种扩展方式：

1. **自定义 Node**：框架节点不够用时，写自己的 node 函数。项目中的 `_logged` 包装器就是一个扩展——给所有节点加了统一的日志 + trace + 超时能力
2. **Patch 底层**：DeepSeek 推理模型的 `reasoning_content` 字段 LangChain 不支持，通过 monkey-patch `_convert_delta_to_message_chunk` 解决
3. **外部系统对接**：interrupt + webhook 对接外部系统（人工客服）

---

### Q8: 你怎么看扣子这类产品？

**低代码 Agent 平台的优势：**

1. **零代码起步**：产品经理、运营人员可以直接搭建简单 Agent
2. **内置插件生态**：飞书、抖音等字节系应用天然集成
3. **快速验证**：一个新功能不用写代码，拖拽配置就能测试
4. **运维托管**：不用操心服务器、LLM API 管理

**低代码 Agent 平台的局限：**

1. **灵活度不足**：自定义逻辑只能在提供的节点类型中选，无法实现项目中的三层校验、路径等级、自定义 trace 等复杂逻辑
2. **状态管理受限**：扣子的工作流偏 Pipeline，难以实现循环、条件回溯、时间旅行
3. **Prompt 管理粗糙**：所有 Agent 共享 Prompt 空间，无法做到项目中 system.md + few-shot 的隔离管理
4. **难以深度定制**：不能做 monkey-patch、不能自定义 tool 的鉴权/限流/审计

**和 LangGraph 这类代码框架怎么选：**

```
场景                                   选型
─────────────────────────────────────────────
快速验证一个简单客服助手                   扣子/Coze
需要复杂状态管理的多 Agent 系统            LangGraph
非技术人员搭建内部工具                     扣子/Coze
需要对每个环节精细控制 + 自定义逻辑          LangGraph
与现有系统深度集成（鉴权 / 数据库 / MQ）    LangGraph
```

项目中这个系统的复杂度（多级校验、路径等级、时间旅行、三层记忆）已经超出了低代码平台的能力边界。但如果要做"客服 FAQ 问答"这样一个简单场景，扣子完全够用。

**回答策略：** 不要说"扣子太简单"，要承认它在特定场景的价值，同时说清楚复杂场景需要代码框架。

---

### Q9: 你平时怎么使用 AI 编程工具？

**使用流程：**

```
需求分析（自己）→ 架构设计（自己+AI辅助）
→ 任务拆分（AI辅助）
→ 生成代码（AI主力，自己Review）
→ 测试（自己跑+AI辅助补充用例）
→ Code Review（自己+AI）
→ 合入

关键原则：AI 写代码，人做决策。
```

具体流程：
1. **需求理解阶段**：自己先理清需求边界，然后让 AI 复述确认
2. **设计阶段**：画架构图/写设计文档，让 AI 挑毛病（"这个设计在高并发下有什么问题？"）
3. **编码阶段**：
   - 大块代码让 AI 生成雏形
   - 关键逻辑（鉴权、数据校验）自己手写
   - 工具函数、单元测试让 AI 写
4. **Review 阶段**：
   - 让 AI 做第一轮 review（找 bug、安全漏洞）
   - 自己做第二轮（检查业务逻辑正确性）

**如何保证 AI 生成代码质量：**

1. **分步生成，不是一次性全部生成**：每次只生成一个函数/一个组件，review 通过后再继续
2. **明确约束**：prompt 中指定"不要用 XXX 库"、"使用 type hints"、"不要加注释"
3. **测试先行**：先让 AI 写单元测试，再让它写实现（TDD 模式）
4. **安全敏感代码自己写**：鉴权、数据校验、加密等手写，不让 AI 生成

**规则文件、测试、Code Review 兜底：**

- **规则文件（CLAUDE.md）**：定义项目规范（代码风格、目录结构、禁止的 API）
- **测试覆盖**：核心逻辑 > 80% 覆盖率，重点是工具函数 + 路由逻辑
- **Code Review**：AI 做第一轮自动化 review + 自己做业务逻辑 review

---

## 第二部分：计算机基础八股

### Q10: Redis 常见数据结构和使用场景

| 结构 | 底层实现 | 场景 | 项目中的使用 |
|------|---------|------|-------------|
| String | SDS（动态字符串） | 缓存、计数器、分布式锁 | `profile:{user_id}` 用户画像缓存 |
| Hash | dict（数组+链表/zipmap） | 对象存储 | `session:{id}` 会话上下文 |
| List | quicklist（ziplist+链表） | 消息队列、时间线 | `session:{id}:msgs` 消息滑动窗口 |
| Set | intset/dict | 标签、去重 | `user:sessions:{id}` 用户会话索引 |
| ZSet | skiplist+dict | 排行榜、优先级队列 | 项目中未使用（可用于延迟队列） |

**Agent 系统里会话状态适合用哪种结构存：**

**Hash**。原因：
- 会话状态是多字段的扁平结构（intent、agent、round_count、entities...）
- Hash 的 HSET/HLEN 可以单字段读写，不用每次都序列化整个对象
- TTL 支持自动过期，适合会话场景（24 小时无操作自动清理）

项目中 `session:{session_id}` 就是 Hash + 消息存 List（LPUSH + LTRIM 维护滑动窗口）。

### Q11: Redis 过期删除策略和内存淘汰策略

**Redis Key 过期后会立刻删除吗？**

不会。Redis 是两种策略的组合：

**惰性删除：**
- 访问 key 时检查是否过期，过期则删除
- 优点：CPU 友好（只检查被访问的 key）
- 缺点：过期 key 可能长时间占内存（一直不被访问）

**定期删除：**
- 每秒执行 10 次（hz=10），每次随机抽查 20 个 key
- 删除其中过期的，如果超过 25% 过期则重复一轮
- 优点：内存不会被过期 key 无限占用

**maxmemory-policy 有哪些：**

| 策略 | 含义 | 适用场景 |
|------|------|---------|
| noeviction | 不淘汰，写操作返回错误 | 数据库场景 |
| allkeys-lru | 对所有 key 做 LRU 淘汰 | 通用缓存 |
| volatile-lru | 对设了 TTL 的 key 做 LRU | 有时效的缓存 |
| allkeys-lfu | 对所有 key 做 LFU 淘汰 | 访问频率差异大的场景 |
| allkeys-random | 随机淘汰 | 均匀访问场景 |
| volatile-ttl | 淘汰 TTL 最小的 | 有时效的业务 |

**缓存会话状态时应该选什么淘汰策略：**

**volatile-lru**。理由：
- 会话 key 通常设了 TTL（项目里是 24h）
- LRU：近期没有活跃的会话优先被淘汰（很久没聊的用户会话）
- 设了 TTL 的 key 才参与淘汰，不走 policy 的无 TTL key（如配置数据）不受影响

### Q12: 缓存穿透、缓存击穿、缓存雪崩

**缓存穿透**（查不存在的数据）
- 现象：请求一个缓存和数据库都不存在的数据，每次穿透到 DB
- 解决：**布隆过滤器**（Bloom Filter）——把所有可能的数据 ID 存在布隆过滤器中，请求来先问布隆，不在则直接返回
- 替代方案：缓存空值（但需设短 TTL 防内存浪费）

**缓存击穿**（热点 key 过期）
- 现象：一个热点 key 刚好过期，大量并发请求同时打到 DB
- 解决：**互斥锁（Mutex Lock）**——第一个请求拿锁去 DB 查，其他请求等待或返回旧缓存
- 替代方案：热点 key 设永不过期（逻辑过期）

**缓存雪崩**（大量 key 同时过期）
- 现象：大量 key 在同一时间过期，大量请求打到 DB
- 解决：**设置随机过期时间**——`TTL = base + random(0, 300)` 避免同时过期
- 预防：Redis 高可用（主从+哨兵）+ 本地缓存兜底

### Q13: Redis Stream 和 Kafka 的区别

| 维度 | Redis Stream | Kafka |
|------|-------------|-------|
| 定位 | 内存数据结构 | 分布式消息系统 |
| 持久化 | 基于 RDB/AOF，重启不丢 | 磁盘持久化，数据可靠性高 |
| 吞吐量 | 单机 ~10 万/秒 | 分区并行，百万级/秒 |
| 消费者组 | Consumer Group 支持 | Consumer Group 成熟 |
| 消息回溯 | 支持，但范围有限 | 支持，可回溯到任意 offset |
| 运维成本 | 低（Redis 自带） | 高（需要 ZK/KRaft） |

**Redis Stream 是否能保证消息不丢：**

有限保证。Redis 的 ACK 机制配合持久化配置（AOF everysec）可以做到**基本不丢**，但不适合关键金融场景——Redis 是 AP 系统（高可用+分区容忍），不是 CP 系统（强一致性+分区容忍）。

**Pending List 是什么：**

每个 Consumer Group 维护一个 Pending List，记录已投递但未 ACK 的消息。消费者 crash 后重新上线，可以从 Pending List 中读取未完成的消息继续处理。

**消息确认 ACK 怎么做：**

```python
# 消费者处理完消息后 XACK
client.xack(stream_name, group_name, message_id)
```

**什么情况下用 Redis Stream，什么情况下用 Kafka：**

```
场景                                   选型
─────────────────────────────────────────────
Agent 间异步通信（低吞吐，低延迟要求）        Redis Stream
请求量小，不想引入 Kafka                   Redis Stream
日志收集、数据管道、高吞吐                 Kafka
必须保证消息不丢、可回溯                   Kafka
已有 Kafka 基础设施                       Kafka
```

### Q14: Transformer 基础

**Self-Attention 计算：**

```
Q = X * W_Q    # Query: 当前 token 想查询什么
K = X * W_K    # Key: 当前 token 有什么特征
V = X * W_V    # Value: 当前 token 的内容

Attention(Q,K,V) = softmax(Q * K^T / sqrt(d_k)) * V
```

关键点：
- Q * K^T：计算每个 token 对之间的注意力分数
- / sqrt(d_k)：缩放，防止内积过大导致 softmax 梯度消失
- softmax：归一化成概率分布
- * V：加权求和得到输出

**Multi-Head Attention 的作用：**

把 Q/K/V 投影到不同的子空间（h 个头），各头独立做 Self-Attention，然后拼接：

```
MultiHead(Q,K,V) = Concat(head_1, ..., head_h) * W_O
其中 head_i = Attention(Q*W_Q_i, K*W_K_i, V*W_V_i)
```

作用：**让模型关注不同位置的不同特征**。一个头可能关注语法关系，另一个头关注语义相似度。

解决"一个 Self-Attention 只能关注一种关系"的限制。

**GPT 和 BERT 的结构差异：**

| 维度 | GPT | BERT |
|------|-----|------|
| 架构 | Decoder-only | Encoder-only |
| Attention | Causal（Masked，只能看左边） | Bidirectional（能看两边） |
| 训练目标 | Autoregressive（预测下一个 token） | Masked LM（预测被 mask 的词） |
| 生成方式 | 自回归 | 需要额外 decoder 或 MLP |
| 擅长 | 文本生成 | 理解任务（分类、NER、QA）|

GPT 是"从左到右"的生成模型，BERT 是"看全图"的理解模型。所以 GPT 适合 chat，BERT 适合分类。

### Q15: SFT、RLHF、DPO 的区别

| 方法 | 思路 | 优点 | 缺点 |
|------|------|------|------|
| SFT | 在高质量数据上微调，让模型学会期望的输出格式 | 简单直白，效果好 | 只能学"说什么"，不能学"不说什么" |
| RLHF | 训练 Reward Model 打分，PPO 优化 | 可以优化复杂目标（有用+无害+诚实） | 训练复杂，不稳定，需要维护 4 个模型 |
| DPO | 直接用偏好数据优化策略，不训练 RM | 简单（只需 SFT 模型 + 偏好对），稳定 | 表达能力可能不如 RLHF |

**为什么 SFT 后还需要偏好优化：**

SFT 只能让模型学会"正确答案长什么样"，但学不会"为什么这个回答比那个好"。

典型例子：
- SFT 数据：用户说"推荐手机" → Agent 回答"推荐 iPhone 15"
- SFT 后：模型知道了"这种问题要推荐商品"
- 但模型不知道：推荐 iPhone 15 比推荐"小米 6"更好（偏好维度）

偏好优化的价值：
1. **区分好坏**：格式都对，但内容的偏好排序需要额外学习
2. **拒绝能力**：学会"不知道的不要编"（SFT 数据都是正确答案，学不会拒绝）
3. **对齐人类价值观**：有用（helpful）vs 无害（harmless）的平衡

---

## 第三部分：算法题

### Q16: 合并两个有序链表

LeetCode 21. 合并两个有序链表

**解法 1：迭代（最推荐，面试首选）**

```python
class ListNode:
    def __init__(self, val=0, next=None):
        self.val = val
        self.next = next

def merge_two_lists(l1: ListNode, l2: ListNode) -> ListNode:
    dummy = ListNode()          # 哑节点，简化边界
    curr = dummy

    while l1 and l2:
        if l1.val <= l2.val:
            curr.next = l1
            l1 = l1.next
        else:
            curr.next = l2
            l2 = l2.next
        curr = curr.next

    # 接上剩余部分
    curr.next = l1 or l2

    return dummy.next
```

**复杂度：**
- 时间：O(m+n)
- 空间：O(1)

**解法 2：递归（加分项，体现函数式思维）**

```python
def merge_two_lists(l1: ListNode, l2: ListNode) -> ListNode:
    if not l1:
        return l2
    if not l2:
        return l1

    if l1.val <= l2.val:
        l1.next = merge_two_lists(l1.next, l2)
        return l1
    else:
        l2.next = merge_two_lists(l1, l2.next)
        return l2
```

**复杂度：**
- 时间：O(m+n)
- 空间：O(m+n)（递归栈空间）

**面试技巧：**
1. **先确认**：有序是升序还是降序？是链表还是数组？链表节点定义是什么？
2. **选迭代**：面试首选迭代，空间 O(1) 是优势
3. **dummy 节点是加分点**：避免了处理头节点的边界情况
4. **`curr.next = l1 or l2`** 代替 while 循环接剩余，更简洁
5. **递归可以提**：体现对递归的理解，但要说明空间开销

---

## 附：面试核心策略

| 问题类型 | 策略 | 例子 |
|---------|------|------|
| 项目深挖 | 先说结论 → 展开细节 → 结合代码 | "分层记忆为了平衡性能与持久化，L1 内存 L2 Redis L3 Chroma" |
| 对比选择 | 分别说优缺点 → 结合场景 → 给出决策 | "BM25 适合精确匹配，向量适合语义，所以我们多路召回" |
| 设计方案 | 说清目标 → 方案对比 → 设计要点 | "层级符合人类认知规律，结构上保持可扩展，考虑了 k 值调优" |
| 八股 | 总分结构 → 关键词先行 → 适当延伸 | "Redis 惰性删除+定期删除配合，前者省 CPU 后者防内存泄漏" |
| 算法 | 确认题意 → 说思路 → 代码 → 复杂度 | 先确认升降序，说 dummy 节点思路，写迭代代码，分析 O(m+n) |
