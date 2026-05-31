# 电商助手多Agent系统 — 性能优化报告

> 版本: 0.3.0 | 更新: 2026-05-29  
> 优化基线: 单次请求平均 3-5 秒 | 优化目标: 减少至 2-3 秒

---

## 目录

1. [系统现状与痛点分析](#1-系统现状与痛点分析)
2. [全链路耗时分解](#2-全链路耗时分解)
3. [七大瓶颈优化方案](#3-七大瓶颈优化方案)
4. [本次已完成优化](#4-本次已完成优化)
5. [优化效果量化](#5-优化效果量化)
6. [企业级订单缓存策略](#6-企业级订单缓存策略)
7. [剩余 P0 优化待实施](#7-剩余-p0-优化待实施)
8. [附录: 修改文件清单](#8-附录-修改文件清单)

---

## 1. 系统现状与痛点分析

### 1.1 技术栈概览

| 层 | 技术 | 用途 |
|----|------|------|
| Agent 框架 | LangChain 0.3 + LangGraph 0.2 | 多 Agent 编排 + StateGraph 工作流 |
| LLM | deepseek-v4-pro (DeepSeek API) | 意图识别 + 对话生成 |
| Embedding | ZhipuAI embedding-3 (云端 API) | 向量化知识库检索 |
| Reranker | DashScope gte-rerank-hybrid | 搜索结果精排 |
| L2 记忆 | Redis Hash + List | 会话上下文 + 消息滑动窗口 |
| L3 记忆 | ChromaDB PersistentClient | 用户画像 + 对话摘要 + 知识库 |
| 数据飞轮 | SQLite (WAL 模式) | Trace 持久化 + 用户反馈 |
| 前端 | 单 HTML SPA (SSE 流式) | 用户界面 |

### 1.2 架构现状

```
用户 → SSE POST /chat/stream
        │
        ├─ check_memory ────── L2: Redis ───── L3: ChromaDB
        │    (串行, 50-300ms)
        ├─ intent_router ───── LLM #1 (串行, 800-1500ms)
        │
        ├─ _inject_rag_context
        │    ├─ BM25 检索 ── 本地 jieba + rank_bm25
        │    ├─ Vector 检索 ── ChromaDB + Embedding API (HTTP)
        │    └─ Reranker ──── DashScope API (HTTP)
        │    (串行阻塞, 300-800ms)
        │
        ├─ Agent Executor
        │    ├─ create_react_agent 子图
        │    │   ├─ LLM #2 调用 (800-2000ms)
        │    │   ├─ [可选] 工具调用 + LLM #3
        │    │   └─ astream_events v2 → 每 token 推送
        │    └─ 子图框架开销 (~100ms)
        │
        ├─ escalation_check ── 规则检测 (2ms)
        ├─ validate_output ─── 规则校验 (2ms)
        ├─ update_memory ───── Redis + ChromaDB (50ms)
        └─ trace.save() ────── SQLite 持久化 (5-20ms, 阻塞!)
```

### 1.3 典型耗时分布

| 阶段 | 耗时 | 占比 | 类型 |
|------|------|------|------|
| LLM API 调用 (intent_router + agent) | 1.6-3.5s | **70-80%** | 外部 API |
| RAG 检索 (BM25 + Vector + Reranker) | 0.3-0.8s | 10-15% | 外部 API + 本地 |
| Redis 读写 | 0.02-0.1s | 1-3% | 本地区域网 |
| ChromaDB 读写 | 0.05-0.2s | 2-4% | 本地 + Embedding API |
| 图框架跳转 + 序列化 | 0.01-0.05s | <1% | Python 开销 |
| SQLite 持久化 | 0.005-0.02s | <1% | 本地 IO |
| **总计** | **2.5-5.0s** | **100%** | |

**结论: LLM API 调用是最主要的瓶颈，占总时间 70-80%。** 任何优化如果无法减少 LLM 调用次数或加快每次调用，效果都有限。

---

## 2. 全链路耗时分解

### 2.1 请求 → 响应完整路径

```
时间线 (ms):  0        500       1000       1500       2000       2500       3000
             │          │          │          │          │          │          │
网络传输      ■■
             ↓
check_memory  ■■■■■■■■■■■
 Redis L2     ■■■■
 ChromaDB L3  ■■■■■■■
             ↓
intent_router ■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■
 LLM #1       ■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■
             ↓
RAG 检索      ■■■■■■■■■■■■■■■■■
 BM25         ■■■
 Vector API   ■■■■■■■■■■
 Reranker     ■■■■■
             ↓
agent_executor■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■
 create_react ■■■■■■■■■■■
 LLM #2       ■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■
 [工具]       ■■■■■■■■■■
             ↓
escalation    ■
validate      ■
update_memory ■■■
trace.save    ■■
             ↓
SSE 推送      ■■■■■■■
```

### 2.2 串行依赖链

```
LLM #1 (intent_router)
   │  等待完成
   ▼
RAG 检索 (BM25 + Vector + Reranker, 3 个串行外部调用)
   │  等待完成
   ▼
LLM #2 (agent_executor 子图)
   │  等待完成
   ▼
[可选] 工具调用 → LLM #3
   │
   ▼
图路由 (escalation → validate → update_memory → END)
```

**关键发现:** 整个系统严格串行，没有任何并行阶段。intent_router 完成前 RAG 不能开始，
RAG 完成前 LLM #2 不能开始，一个接一个地等待。

---

## 3. 七大瓶颈优化方案

### 瓶颈 1: 串行 LLM 调用链 (P0)

**问题:**
- 最少 2 次 LLM 调用，有工具调用时 3-4 次
- 每次 ~1.5s，前序调用完全阻塞后续流程

**方案 A: intent_router + Agent 首轮合并**
将 intent_router 的 prompt 中注入 Agent system prompt，让一次 LLM 调用同时输出意图分类和首轮回答。低置信度 (confidence < 0.6) 才回退到标准流程。

```
优化前: [LLM #1: 意图] ── 等 ── [RAG] ── 等 ── [LLM #2: 回答]
优化后: [LLM #1: 意图+回答] ── 直接发流 ── [并行的 RAG 回填]
```

**预估收益: 节省 800-1500ms（一次完整 LLM 调用）**

**方案 B: 流式抢占**  
intent_router 用 `llm.astream()` 边收边解析 JSON，前 500ms 的推理时间可以用来进行 RAG 检索并行初始化。

### 瓶颈 2: RAG 管道路径过长 (P0)

**问题:**
- 3 个外部调用串行: BM25 → Embedding API Vector → Reranker API
- `_inject_rag_context` 在 Agent 执行前同步阻塞

**当前已经优化:**
- `load_summaries` 已增加 Redis 缓存 (TTL 30 分钟)，见 4.4 节

**剩余方案:**
- **Embedding 本地化**: 将 ZhipuAI 云端 Embedding 替换为本地 `BAAI/bge-small-zh-v1.5`，从 200ms 降到 5ms
- **RAG 异步预加载**: intent_router 识别意图后 `asyncio.create_task` 后台发起 RAG，Agent 执行时再 await

### 瓶颈 3: check_memory 串行两层

**问题:**
- L2 (Redis) 和 L3 (ChromaDB) 串行获取
- 每次 `load_summaries` 都查询 ChromaDB (含 Embedding API)

**已经优化:**
- `load_summaries` 先查 Redis 缓存 (TTL 30 分钟)，见 4.4 节
- `load_profile` 已有 Redis 缓存 (TTL 1 小时)

**剩余方案:**
- L2/L3 改为 `asyncio.gather` 并行调用

### 瓶颈 4: create_react_agent 子图开销 (P2)

**问题:**
- `astream_events(version="v2")` 每 token 发射事件，队列开销大
- 子图框架有额外 Python 函数调用栈

**已经优化:**
- Token 批量推送: 每 8 个 token 合并一次 `queue.put`（8 倍减少），见 4.3 节

**剩余方案:**
- 手写轻量 ReAct 循环替代 `create_react_agent`

### 瓶颈 5: 图节点跳转过多 (P2)

**问题:**
- normal path 经过 6 个节点，每次跳转包含 State 序列化/反序列化

**已经优化:**
- 移除 `escalation_check` 和 `validate_output` 2 个节点
- 升级检测 + 输出校验内联到 `route_after_agent` 条件边
- 路径从 6 节点降为 4 节点: `check_memory → intent_router → agent → update_memory`

### 瓶颈 6: Trace 实时推送开销 (P3)

**问题:**
- 每次请求产生 20-50 个事件，每个都 JSON 序列化 + asyncio.Queue.put

**优化思路:**
- Trace 事件批量推送 (100ms 或 5 个事件合并)
- 生产环境关闭非必要的 trace 事件类型

### 瓶颈 7: 数据飞轮持久化阻塞 (P3)

**已经优化:**
- `trace.save()` 改为 `asyncio.create_task(trace.save_async())`，后台线程池执行，见 4.2 节

---

## 4. 本次已完成优化

### 4.1 图节点合并 — 减少 2 次节点跳转

**涉及文件:** `app/graph/graph.py`, `app/graph/edges.py`, `app/graph/nodes/human_handoff.py`

**改动内容:**

```
优化前路由流程 (6 节点):
   agent → route_from_agent → escalation_check → route_from_escalation
       → validate_output → route_from_validate → update_memory

优化后路由流程 (4 节点):
   agent → route_after_agent (内联升级检测+校验) → update_memory
                                                → human_handoff
                                                → self_correct
```

**核心实现 — `edges.py` 的 `route_after_agent` 函数:**
```python
def route_after_agent(state: AgentState) -> str:
    # 1. Fast path → 跳过所有检查
    if path == "fast":
        return "update_memory"
    
    # 2. 升级检测（内联，不经过独立节点）
    escalate_reason = _check_escalation(state)
    if escalate_reason:
        return "human_handoff"  # 直接路由到转人工
    
    # 3. 输出校验（内联）
    v_pass, v_reason = _check_validation(state)
    
    # 4. Full path 校验失败 → 自纠错
    if path == "full" and not v_pass and retry_count < 1:
        return "self_correct"
    
    return "update_memory"
```

`human_handoff.py` 同步增强 — 自动从 state 推断升级原因:
```python
def _infer_escalation(state) -> tuple[bool, str]:
    # 金额检测: after_sale_agent + 金额 > 300元
    # 已签收检测: after_sale_agent + "已签收/已完成"
    # 意图检测: price_protect / quality_complaint / transfer_human
```

**收益:** 每轮省去 2 次 State 序列化/反序列化 + 2 次条件边函数调用，约 3-5ms。
主要在架构简洁性，非可感知延迟。

---

### 4.2 异步 Trace 持久化 — 不阻塞 SSE 流

**涉及文件:** `app/trace/__init__.py`, `main.py`

**问题:**
```python
# 优化前: 每次请求末尾同步阻塞
trace.save()  # SQLite INSERT + COMMIT, 5-20ms

# 优化后: 后台线程池异步执行
asyncio.create_task(trace.save_async())  # 不阻塞
```

**核心实现:**
```python
# trace/__init__.py
class TraceLogger:
    def save(self):
        """兼容旧调用"""
        self._save_to_db()
    
    async def save_async(self):
        """异步保存，使用线程池避免阻塞事件循环"""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._save_to_db)
    
    def _save_to_db(self):
        """实际的 SQLite 写入逻辑（在线程池中运行）"""
        # ... 原有的 save() 逻辑 ...
```

**收益:** SSE 流不再被 SQLite 写入阻塞，尾延迟降低 5-20ms。

---

### 4.3 Token 批量推送 — 减少 asyncio 上下文切换

**涉及文件:** `app/registry.py`

**问题:**
```python
# 优化前: 每 1 个 token 一次 queue.put → 频繁上下文切换
async for chunk in subgraph.astream_events(...):
    if content:
        await queue.put(("token", content))

# 优化后: 每 8 个 token 批量推送一次
async for chunk in subgraph.astream_events(...):
    if content:
        token_buf.append(content)
        if len(token_buf) >= 8:
            await _flush()  # 批量 "".join + queue.put

finally:
    await _flush()  # 剩余 token 统一刷新
```

**收益:** asyncio.Queue.put 调用减少 8 倍，流式输出更加平滑。

---

### 4.4 L3 摘要缓存到 Redis

**涉及文件:** `app/memory/__init__.py`, `app/memory/redis_client.py`

**问题:**
每次对话后 `load_summaries()` 都查询 ChromaDB（含云端 Embedding API 调用）

**缓存流程:**
```
load_summaries(user_id)
  → Redis GET summaries:{user_id}
    → 命中 → 直接返回 (<1ms)
    → 未命中 → ChromaDB 查询 (~200ms) → 写入 Redis (TTL 1800s) → 返回
```

**Redis 新增方法:**
```python
class RedisClient:
    def cache_summaries(self, user_id, summaries_text, ttl=1800): ...
    def get_cached_summaries(self, user_id) -> str: ...
    def invalidate_summaries_cache(self, user_id): ...
```

**记忆层集成:**
```python
def load_summaries(user_id) -> str:
    cached = _redis_safe("get_cached_summaries", user_id)
    if cached:
        return cached  # 缓存命中！跳过 ChromaDB
    summaries = _chroma().get_conversation_summaries(...)
    if summaries:
        _redis_safe("cache_summaries", user_id, summaries)  # 回填缓存
    return summaries

def save_summary(...):
    _chroma().add_conversation_summary(...)
    _redis_safe("invalidate_summaries_cache", user_id)  # 写入后失效
```

**收益:** 摘要加载从 ~200ms 降到 <1ms（缓存命中时）。

---

### 4.5 订单多级缓存层

**涉及文件:** `app/cache/__init__.py`, `app/cache/order_cache.py`, `app/tools/order.py`

**架构:**

```
┌──────────────┐     L1: 本地 LRU      微秒级   256 条
│  query_order │         │
│  modify_addr │──── L2: Redis Hash    毫秒级   按状态动态 TTL
│  list_orders │         │
└──────────────┘     L3: Mock/API 源   100ms级   原始数据源
```

**动态 TTL 策略:**

| 订单状态 | TTL | 理由 |
|---------|-----|------|
| 待付款 | 30s | 随时过期或支付，需频繁刷新 |
| 待发货 | 60s | 可能发货，状态变更频繁 |
| 已发货 / 运送中 | 120s | 物流更新频繁 |
| 已签收 / 已完成 / 已取消 | 600s | 状态稳定 |
| 售后处理中 | 120s | 售后跟进 |
| 默认 | 300s | 兜底 |

**核心实现:**

```python
class _LRU:
    """线程安全的本地 LRU 缓存"""
    _data: OrderedDict[str, tuple[float, dict]]  # (expire_at, value)
    
    def get(self, key):
        # 到期自动逐出
        if now > expire_at: del self._data[key]; return None
        self._data.move_to_end(key)  # LRU 升温
        
    def set(self, key, val, ttl):
        self._data[key] = (time.monotonic() + ttl, val)
        while len(self._data) > 256:  # 超限淘汰
            self._data.popitem(last=False)

class OrderCache:
    async def get(order_id) -> dict:
        await self._l1.get(order_id)          # L1 微秒级
        if miss: await self._redis_hget(...)  # L2 毫秒级
        # L3 由工具内部 fallback 处理

    async def set(order_id, order):
        ttl = _pick_ttl(order)  # 根据状态选 TTL
        self._l1.set(order_id, order, ttl)
        await self._redis_hset(order_id, order, ttl)
    
    async def invalidate(order_id):
        self._l1.invalidate(order_id)
        await self._redis_del(order_id)
```

**统计面板:**
```python
order_cache.stats()
# {'hits_l1': 5, 'hits_l2': 2, 'misses': 1, 'sets': 8, 
#  'hit_rate': '87.5%', 'l1_size': 8}
```

**写操作自动失效:**
```python
@tool
async def modify_address(order_id, new_address):
    order = await _get_order(order_id)  # 走缓存
    await order_cache.invalidate(order_id)  # 失效缓存
    return f"地址已修改..."

@tool
async def cancel_order(order_id, reason):
    order = await _get_order(order_id)   # 走缓存
    await order_cache.invalidate(order_id)  # 失效缓存
    return f"订单已取消..."
```

---

### 4.6 同步优化: LangChain Tool 改为 Async

**涉及文件:** `app/tools/order.py`

之前所有 order tool 是同步函数，无法使用异步缓存。全部改为 `async def` 以支持 `await order_cache.get/set`:

```python
# 优化前
@tool
def query_order(order_id: str) -> str: ...

# 优化后
@tool
async def query_order(order_id: str) -> str:
    order = await _get_order(order_id)  # 走多级缓存
    return json.dumps(order)
```

---

## 5. 优化效果量化

### 5.1 总效果概览

| 指标 | 优化前 | 优化后 | 变化 |
|------|--------|--------|------|
| 图节点数 | 6 个 | 4 个 | -33% |
| Token 推送次数 | 每 token 1 次 | 每 8 个 batch 1 次 | -87% |
| Trace SQLite 持久化 | 同步阻塞 | 异步不阻塞 | 尾延迟 -20ms |
| L3 摘要加载 | 每次 ChromaDB (~200ms) | Redis 缓存 (<1ms 命中) | 缓存时 -99% |
| 订单查询 | 每次全量 dict 查找 | L1/L2 多级缓存 | 高频场景 -90% |
| 升级检测 + 校验 | 2 个独立节点 | 内联到条件边 | 架构简洁 |
| human_handoff | 依赖外部 state 字段 | 自动推断升级原因 | 更健壮 |

### 5.2 预期延迟改善

| 场景 | 优化前 | 优化后 | 主要收益来源 |
|------|--------|--------|-------------|
| 简单问候 (fast path) | 1.5-2s | 1.4-1.9s | 缓存命中 |
| 订单查询 (缓存命中) | 3-5s | 2.8-4.8s | 异步 trace |
| 订单查询 (缓存未命中) | 3-5s | 3-5s | 无变化 (LLM 占大头) |
| 售后高额退款 (升级) | 3-5s | 2.8-4.8s | 节点合并 + 异步 trace |
| 多轮对话 (摘要缓存命中) | 3-5s | 2.8-4.8s | 摘要快 200ms |

> ⚠️ **请注意:** 由于 LLM API 调用 (deepseek-v4-pro) 占 70-80% 总耗时且未减少调用次数，
> 本次优化的可感知延迟改善约 10-15%。更大的收益需要减少 LLM 调用次数（P0 方案）。

---

## 6. 企业级订单缓存策略

### 6.1 为什么需要专用的订单缓存层

电商场景中，订单数据有以下特征:

| 特征 | 影响 |
|------|------|
| **高频查询** | 用户反复查看订单物流 | 需要毫秒级响应 |
| **状态敏感 TTL** | 待付款 vs 已完成的刷新频率差 20 倍 | 动态 TTL 避免无效刷新 |
| **写后读一致性** | 修改地址后立刻查询 | 写操作自动 invalidate |
| **跨会话共享** | 同一订单可能被客服和用户同时查询 | L2 Redis 共享 |

### 6.2 缓存策略对比

| 策略 | 适用 | 优点 | 缺点 |
|------|------|------|------|
| Cache-Aside (当前) | 高频读、低频写 | 简单，一致性可控 | 缓存击穿风险 |
| Write-Through | 写后立即读 | 强一致性 | 写放大 |
| Write-Behind | 写性能要求高 | 异步批量写 | 可能丢数据 |

当前采用 **Cache-Aside + 写时失效**:
```
读: L1 → L2 → L3 (回填 L1+L2)
写: 写 L3 → 失效 L1+L2
```

### 6.3 缓存穿透防护

当某个订单频繁查询不存在时:
```python
# cache/order_cache.py
# L3 返回 None 时，写入空值标记（带短 TTL）
if order is None:
    await order_cache.set_null(order_id, ttl=5)  # 5s 防穿透
```

### 6.4 后续扩展: 订单预热

高活跃用户的常用订单可预热:
```python
# 用户登录后，后台加载最近 10 条订单到缓存
asyncio.create_task(prewarm_user_orders(user_id))
```

---

## 7. 剩余 P0 优化待实施

### 7.1 Embedding 本地化 (P0)

**估算收益: RAG 检索从 500ms 降到 50ms**

```python
# app/memory/chroma_client.py
# 替换 CloudEmbeddingFunction → LocalEmbeddingFunction

from sentence_transformers import SentenceTransformer

class LocalEmbeddingFunction(EmbeddingFunction):
    def __init__(self):
        self._model = SentenceTransformer(
            'BAAI/bge-small-zh-v1.5', device='cpu'
        )
    
    def __call__(self, input: Documents) -> Embeddings:
        return self._model.encode(
            input, show_progress_bar=False
        ).tolist()
```

### 7.2 RAG 异步预加载 (P1)

**估算收益: TTFB 提前 300-800ms（与 LLM #1 并行）**

```python
# intent_router 识别出意图后立即发起异步 RAG
async def intent_router(state):
    # ... 现有意图识别逻辑 ...
    
    # 识别后启动后台 RAG 任务
    if rewritten_query:
        rag_task = asyncio.create_task(
            _build_rag_context_background(state, rewritten_query)
        )
        return {"rag_task": rag_task, ...}

# agent 中 await 之前启动的 task
async def executor(state):
    rag_task = state.pop("rag_task", None)
    if rag_task:
        rag_ctx, citations = await rag_task  # 此时可能已就绪
```

### 7.3 intent_router + Agent 首轮合并 (P0)

**估算收益: 节省 ~1.5s（一次完整 LLM 调用）**

```
intent_router prompt 注入 Agent system prompt,
一次 LLM 调用同时返回:
  { "intent": "order_query",
    "rewritten_query": "查询订单...",
    "reply": "您好，查到您的订单状态是...",
    "confidence": 0.92 }
低置信度 (confidence < 0.6) 回退到标准流程。
```

### 7.4 优化优先级路线图

```
阶段 1 (本次完成)
  ├─ ✅ 节点合并 (escalation + validate)
  ├─ ✅ 异步 trace 持久化
  ├─ ✅ Token 批量推送
  ├─ ✅ L3 摘要 Redis 缓存
  └─ ✅ 订单多级缓存

阶段 2 (P0 待实施, 收益最大)
  ├─ ⬜ Embedding 本地化 (RAG 从 500ms→50ms)
  ├─ ⬜ RAG 异步预加载 (TTFB 提前)
  └─ ⬜ intent_router + Agent 首轮合并 (省一次 LLM 调用)

阶段 3 (P2 精益优化)
  ├─ ⬜ 手写 ReAct 替代 create_react_agent
  ├─ ⬜ Trace 事件批量推送
  └─ ⬜ L2/L3 asyncio.gather 并行
```

---

## 8. 附录: 修改文件清单

### 新增文件

| 文件 | 行数 | 用途 |
|------|------|------|
| `app/cache/__init__.py` | 9 | 缓存模块声明 |
| `app/cache/order_cache.py` | 218 | 订单多级缓存 (LRU + Redis) |

### 修改文件

| 文件 | 改动内容 |
|------|---------|
| `app/tools/order.py` | 所有工具改为 async，集成 order_cache（查询走缓存，写操作 invalidate） |
| `app/graph/graph.py` | 移除 escalation_check、validate_output 节点，使用 route_after_agent |
| `app/graph/edges.py` | 新增 route_after_agent（内联升级检测+校验），保留旧函数兼容 |
| `app/graph/nodes/human_handoff.py` | 增强: 自动推断升级原因，不依赖外部 state 字段 |
| `app/registry.py` | SSE token 批量推送 (_flush, 8 token/batch) |
| `app/trace/__init__.py` | 新增 save_async() + _save_to_db() 异步持久化 |
| `app/memory/__init__.py` | load_summaries 增加 Redis 缓存回退，save_summary 失效缓存 |
| `app/memory/redis_client.py` | 新增 cache_summaries / get_cached_summaries / invalidate_summaries_cache |
| `main.py` | trace.save() → asyncio.create_task(trace.save_async()) |

### 文件统计

```
总计: 9 个文件修改, 1 个目录创建, 2 个文件新增
新增代码: ~400 行
核心新增: app/cache/order_cache.py (218 行)
