# 性能分析报告 — AI 回复慢的原因与解决方案

## 一、全链路耗时分解

一条消息从发送到收到回复，串行经过以下阶段（实测估算）：

```
用户发送消息 ──→ 网络传输 (5-20ms)
                → check_memory (50-300ms)        ← Redis L2 + ChromaDB L3
                → intent_router (800-1500ms)      ← 1次 LLM 调用
                → agent_executor:
                    → _inject_rag_context (300-800ms)  ← BM25 + Vector + Reranker
                    → create_react_agent 子图:
                        → LLM thinking (800-2000ms)    ← 1次 LLM（主要耗时）
                        → [可能] 工具调用 + LLM 续答   ← 又 1-2 次 LLM
                → escalation_check (1-2ms)        ← 仅规则
                → validate_output (1-2ms)          ← 仅规则
                → update_memory (20-50ms)          ← Redis + ChromaDB
                → trace.save() (5-20ms)            ← SQLite 写入
```

**典型总耗时：2.5s ~ 5s+**（其中 LLM API 占 70-80%）

---

## 二、七大瓶颈逐一分析

### 瓶颈 1：串行 LLM 调用链（最严重）

```
用户消息 → intent_router(LLM) → agent_executor(LLM) → [工具→LLM] → 响应
         ↑ 串行等待           ↑ 串行等待           ↑ 串行等待
```

- 最少 **2 次** LLM 调用（intent_router + agent），有工具调用时 3-4 次
- 每次 LLM 调用 800ms-2s，首字 TTFB 被前序调用阻塞
- **每个 LLM 调用都是完整的 HTTP 请求**（langchain → OpenAI API），没有复用连接

**优化方案：**
- **intent_router + agent 首轮 LLM 合并**：在 intent_router 的 prompt 中注入 Agent 的 system prompt，结果中直接包含 agent_output，节省 1 次 RTT
- **流式抢占**：intent_router 直接用 `response = llm.astream()` 流式解析 JSON（边收边解析），完成后立即转发给 agent，不要等 JSON 全部收完
- **工具调用并行化**：create_react_agent 默认串行调用工具，改用自己的 ReAct 循环，将独立工具调用（如查订单+查物流）并行发出

### 瓶颈 2：RAG 管道路径过长且阻塞 Agent

```python
_inject_rag_context(state)
  → _build_rag_context(state)
    → get_hybrid_search().search(query, top_k=8)  # 阻塞！
      → BM25 search (top 30)    # 本地分词+BM25
      → Vector search (top 30)  # ChromaDB + 云端 Embedding API（HTTP 请求）
      → Merge + Reranker        # 又一个 HTTP 请求或本地 CrossEncoder
```

HybridSearch 在 **Agent 执行之前同步阻塞**，且包含三个外部调用。

**优化方案：**
- **Embedding 本地化**：用 `BAAI/bge-small-zh-v1.5` 本地模型替代云端 Embedding API，消除 HTTP 延迟（200ms→5ms）
- **Reranker 降级**：默认 RRF 融合（无网络开销）就够了，只在最终输出前做一次轻量 Re-rank
- **RAG Context 异步预加载**：intent_router 识别出意图后，立即异步发起 RAG 检索（不 await），等 agent 真正需要时再 await 结果
- **结果缓存**：相同 query 的 RAG 结果缓存 5 分钟（Redis 或内存 LRU），实测电商 FAQ 重复率约 30%

### 瓶颈 3：check_memory 同步串行两层

```python
def check_memory(state):
    # L2: Redis — 同步网络调用
    session = get_session(session_id)
    recent = get_recent_messages(session_id)
    
    # L3: ChromaDB — 又一个网络调用（Embedding API）
    profile = load_profile(user_id)
    summaries = load_summaries(user_id)
```

**优化方案：**
- **L3 预先缓存到 Redis**：已实现 `cache_profile`，但 `load_summaries` 没有缓存。补充 `cache_summaries` 到 Redis，TTL 30 分钟
- **消息加载优化**：Redis 的 `lrange` 取消息不需要每次都反序列化 JSON，考虑改为 2 次 lrange 分别取角色和内容减少反序列化
- **并行加载 L2/L3**：Python asyncio.gather 同时发起 Redis 和 ChromaDB 请求

### 瓶颈 4：create_react_agent 子图开销

```python
subgraph = create_react_agent(model=llm, tools=..., prompt=...)
```

- LangGraph 的 `create_react_agent` 内部有自身的状态管理和事件循环
- `astream_events(version="v2")` 每次产生大量事件（每 token 一个），前端 SSE 队列有 asyncio.Queue put 开销
- 子图编译和执行有额外 Python 函数调用开销

**优化方案：**
- **替换为手写 ReAct 循环**：对于简单的电商 Agent，自己实现 10-15 行的 ReAct 循环比 `create_react_agent` 轻量得多，省去子图事件发射开销
- **控制 stream 事件粒度**：`version="v2"` 事件太多，改为 `version="v1"` 或只订阅 `on_chat_model_stream` 和 `on_tool_end`
- **减少 token 级 queue.put 调用**：改为每 5-10 个 token 批量推送一次，减少 asyncio 上下文切换

### 瓶颈 5：图节点跳转过多（路由开销）

一个 normal path 请求要经过：**6 个节点**

```
check_memory → intent_router → agent → escalation_check → validate_output → update_memory → END
```

每个节点切换有 State 序列化/反序列化 + 条件边函数调用。

**优化方案：**
- **合并小节点**：`escalation_check`（2ms）+ `validate_output`（2ms）可以直接合并到 `update_memory` 中，省去 2 次节点跳转
- **fast path 跳过校验和升级检测**：对于高置信度的简单查询（问候/告别），直接从 agent 跳到 update_memory

### 瓶颈 6：Trace 系统实时推送开销

```python
# trace/__init__.py 每个事件都 push_trace
def _log(self, event_type, data, duration_ms=0):
    ...
    push_trace(asdict(ev))  # 每个事件都序列化+放入队列

# graph.py 每个节点包装
def _logged(node_fn, name):
    t0 = time.time()
    result = node_fn(state)  # 节点执行
    elapsed = time.time() - t0
    if trace:
        trace.node_complete(name, elapsed * 1000)  # 又一个事件
```

一次请求产生 20-50 个 trace 事件，每个事件 JSON 序列化 + asyncio.Queue.put + SSE 推送。

**优化方案：**
- **批量推送**：攒 5 个事件或 100ms 间隔，批量推送一次
- **生产环境关闭 trace 持久化**：`trace.save()` 每次写 SQLite，改为批量写入或异步线程写入

### 瓶颈 7：数据飞轮持久化阻塞

```python
# main.py 结尾
trace.request_done(trace.total_duration())
trace.save()   # ← SQLite INSERT + COMMIT，阻塞 SSE 流
```

每次请求结束，TraceLogger.save() 同步写 SQLite（INSERT requests + INSERT traces × N）。

**优化方案：**
- **改为异步写**：`save()` 放入后台线程或 asyncio.create_task
- **批量提交**：攒 10 个请求一次提交
- **飞轮独立连接**：使用单独的 SQLite 连接，避免与主流程争锁

---

## 三、企业级优化方案汇总（按收益排序）

| 优先级 | 优化项 | 预估效果 | 难度 |
|--------|--------|----------|------|
| **P0** | intent_router 与 agent 首轮 LLM 合并为一次调用 | **节省 800-1500ms** | 中 |
| **P0** | Embedding 本地化 + 缓存 | **节省 300-800ms**（RAG 从 500ms→20ms） | 中 |
| **P1** | 异步预加载 RAG（非阻塞） | **Agent 首字 TTFB 提前 300-800ms** | 低 |
| **P1** | 工具调用并行化 | 依赖场景，查订单+物流可省 1 次 LLM 调用 | 高 |
| **P2** | 手写轻量 ReAct 替代 create_react_agent | **每轮节省 50-100ms** 框架开销 | 中 |
| **P2** | L3 摘要缓存到 Redis | 节省 50-200ms | 低 |
| **P2** | 小节点合并（escalation+validate） | 节省 2 次图跳转（~5ms） | 低 |
| **P3** | Trace 事件批量推送 | 减少 SSE 压力 | 低 |
| **P3** | 飞轮异步持久化 | 不阻塞主流程 | 低 |
| **P3** | asyncio.gather 并行 L2/L3 | 节省 50-100ms | 低 |

---

## 四、推荐立即实施的高性价比方案

### 方案 A：Embedding 本地化 + RAG 缓存（P0）

```python
# app/memory/chroma_client.py
# 替换 CloudEmbeddingFunction 为本地模型
from sentence_transformers import SentenceTransformer

class LocalEmbeddingFunction(EmbeddingFunction):
    def __init__(self):
        self._model = SentenceTransformer('BAAI/bge-small-zh-v1.5', device='cpu')
    
    def __call__(self, input: Documents) -> Embeddings:
        return self._model.encode(input, show_progress_bar=False).tolist()
```

### 方案 B：异步预加载 RAG（P1）

```python
# 在 intent_router 识别意图后，立即异步发起 RAG 检索
async def intent_router(state):
    # ... 现有逻辑 ...
    
    # 识别出 intent 和 agent 后，启动后台 RAG 任务（不 await）
    rag_task = asyncio.create_task(_build_rag_context_async(state, rewritten_query))
    
    # 把 task 存入 state，agent 执行时再 await
    return {"rag_task": rag_task, ...}

# agent 中取之前启动的 task
async def executor(state):
    rag_task = state.pop("rag_task", None)
    if rag_task:
        rag_ctx, citations = await rag_task  # 到这里可能已经完成了
        # ...
```

### 方案 C：intent_router + Agent 首轮合并（P0）

将 intent_router 的输出直接包含 Agent 的 system prompt 指引，让一次 LLM 调用同时完成分类和首轮回答。低置信度才回退到标准流程。

---

## 五、TTFB 优化前后对比（预期）

| 阶段 | 优化前 | 优化后 |
|------|--------|--------|
| TTFB（首字时间） | ~2.5s | ~1.2s |
| 完整回复时间 | ~4s | ~2.5s |
| LLM 调用次数 | 3-4 次 | 2-3 次 |
| RAG 耗时 | ~500ms（阻塞） | ~20ms（缓存命中）或~50ms（本地） |
