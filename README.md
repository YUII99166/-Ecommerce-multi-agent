<div align="center">

# 🛒 多模态电商助手 — Multi-Agent 系统

### *LangGraph 驱动的智能电商多智能体协作平台*

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat&logo=python)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2-1C3C3C?style=flat&logo=langchain)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110-009688?style=flat&logo=fastapi)
![ChromaDB](https://img.shields.io/badge/ChromaDB-0.5-FC6E6E?style=flat)
![Redis](https://img.shields.io/badge/Redis-5.0-DC382D?style=flat&logo=redis)

**三级意图树 🌲 · 12 Agent 协同 🤖 · 思维链推理 🧠 · 全链路白盒追踪 🔍**

</div>

---

## 📋 项目概述

多模态电商助手是一个基于 **LangGraph StateGraph** 构建的企业级多智能体协作平台，专为电商全链路场景设计。系统采用 **三级意图识别树 + 混合记忆架构 + 思维链推理**，通过 12 个垂直领域 Agent 协同工作，覆盖售前咨询、订单管理、售后服务、运营分析等全流程业务。

```
用户输入
   │
   ▼
┌──────────────────────┐
│   Query Rewriter     │  ← 思维链：上下文补全 + 指代消解 + 实体提取
│   (查询改写节点)      │      "怎么申请" → "怎么申请退货" [order_id=xxx]
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│   三级意图识别树      │  ← 三阶段流水线
│   Intent Router      │
│                      │      预设精准匹配 (0ms)
│   L1: 领域           │      └→ 关键词正则匹配 (0ms)
│    ├─ shopping       │           └→ LLM 三级分类 (5s 超时)
│    ├─ order          │                ├─ 置信度 < 0.5 → 兜底
│    ├─ after_service  │                ├─ 0.5 ≤ 置信度 < 0.8 → 反问澄清
│    ├─ customer_service│               └─ 置信度 ≥ 0.8 → 路由到 Agent
│    ├─ complaint      │
│    ├─ operation      │     输出: L1领域 + L2类目 + L3话题 + 置信度
│    └─ general        │
│   L2: 类目 (36个)     │
│   L3: 话题 (80+)     │
└──────────┬───────────┘
           │
           ▼
    ┌──────┴──────┐
    │  三层路径系统  │
    │              │
    │ Fast (0.1s)  │ ← 问候/感谢/告别，跳过Agent直接回复
    │ Normal (1s)  │ ← 订单查询/商品推荐，标准Agent处理
    │ Full (3s)    │ ← 售后/投诉/运营，含输出校验+自纠错
    └──────┬──────┘
           │
           ▼
┌──────────────────────────────────────────────┐
│             12 个专业 Agent                   │
│                                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────────┐ │
│  │Shopping  │ │  Order   │ │  After Sale  │ │
│  │Guide     │ │  Agent   │ │  售后处理     │ │
│  │售前导购   │ │ 订单管理  │ │  退换修退款   │ │
│  └──────────┘ └──────────┘ └──────────────┘ │
│  ┌──────────┐ ┌──────────┐ ┌──────────────┐ │
│  │Price     │ │  Review  │ │  Customer    │ │
│  │Compare   │ │  Agent   │ │  Service     │ │
│  │比价优惠   │ │ 评价分析  │ │  客服咨询     │ │
│  └──────────┘ └──────────┘ └──────────────┘ │
│  ┌──────────┐ ┌──────────┐ ┌──────────────┐ │
│  │Data      │ │  Risk    │ │  Content     │ │
│  │Analysis  │ │  Control │ │  Review      │ │
│  │数据分析   │ │ 风险控制  │ │  内容审核     │ │
│  └──────────┘ └──────────┘ └──────────────┘ │
│  ┌──────────┐ ┌──────────┐ ┌──────────────┐ │
│  │Quality   │ │ Strategy │ │  General     │ │
│  │Check     │ │  Agent   │ │  Agent       │ │
│  │质量检测   │ │ 战略分析  │ │  通用兜底     │ │
│  └──────────┘ └──────────┘ └──────────────┘ │
└──────────────────────┬───────────────────────┘
                       │
          ┌────────────┴────────────┐
          ▼                         ▼
┌──────────────────┐   ┌──────────────────────┐
│  内联升级检测      │   │  输出校验 + 自纠错    │
│                   │   │                      │
│  Agent执行后自动   │   │  Fast → 跳过校验      │
│  检查升级条件：     │   │  Normal → 基础校验    │
│  ├─ 金额>300元     │   │  Full → 完整校验链    │
│  ├─ 质量投诉       │   │  ├─ 内容非空检查      │
│  ├─ 价保理赔       │   │  ├─ 错误标记检测      │
│  ├─ 用户要求转人工   │   │  ├─ 长度合理性校验    │
│  └─ 已签收退货     │   │  └─ 失败→self_correct │
│                   │   │       ↻ 最多重试2次    │
│  触发 → 转人工     │   └──────────────────────┘
└──────────────────┘
                       │
                       ▼
┌────────────────────────────────────────────────┐
│              混合记忆系统 Memory                 │
│                                                │
│  L1: Redis 短期记忆 (当前会话, 滑动窗口)          │
│  L2: Redis 跨轮上下文 (key_entities, 画像)       │
│  L3: ChromaDB 长期记忆 + BM25 关键词 + Reranker  │
│       └→ 混合检索 → 精排 → 注入 Agent Prompt     │
└────────────────────────────────────────────────┘
                       │
                       ▼
┌────────────────────────────────────────────────┐
│         全链路白盒追踪 TraceLogger               │
│                                                │
│  TS   TYPE           DATA                      │
│  t1   request_start  "帮我查一下物流"             │
│  t2   memory_read    L3: 用户画像已加载           │
│  t3   intent         L1=order L2=order_query     │
│  t4   route          intent_router → order_agent │
│  t5   llm_thinking   思维链推理过程...             │
│  t6   tool_call      query_order(id="xxx")       │
│  t7   tool_result    {status: "已发货", ...}      │
│  t8   agent_output   "您的订单已发货..."           │
│  t9   validation     passed: true                │
│  t10  memory_write   L2: last_order_id 已更新    │
│                                                │
│  → SSE 实时推送前端      → SQLite 持久化到飞轮     │
└────────────────────────────────────────────────┘
```

---

## 🧠 核心技术亮点

### 🌲 三级意图识别树

系统采用 **L1 → L2 → L3** 三级意图分类架构，覆盖电商全场景：

```
L1: shopping (购物决策)
  ├─ L2: product_recommend → L3: by_category / by_budget / compare / similar_find / collocation
  ├─ L2: product_inquiry   → L3: ask_detail
  ├─ L2: price_compare     → L3: compare_price / find_coupon
  └─ L2: review_analysis   → L3: check_review / check_rating

L1: order (订单管理)
  ├─ L2: order_query       → L3: check_status / track_logistics / view_all
  ├─ L2: order_modify      → L3: change_address / cancel_order / modify_attr
  ├─ L2: order_urge        → L3: urge_ship / urge_delivery
  ├─ L2: order_confirm     → L3: confirm_receipt / extend_receipt
  └─ L2: order_merge_split → L3: merge / split

L1: after_service (售后服务)
  ├─ L2: return_goods      → L3: check_policy / apply_return / quality_issue
  ├─ L2: exchange_goods    → L3: apply_exchange / check_exchange
  ├─ L2: refund            → L3: apply_refund / refund_status
  ├─ L2: repair            → L3: apply_repair
  ├─ L2: price_protect     → L3: apply_protect
  └─ L2: resend            → L3: apply_resend

L1: customer_service (客服咨询)    → L2: 6类  → L3: 15+话题
L1: complaint (投诉纠纷)           → L2: 3类  → L3: 5+话题
L1: operation (运营后台)           → L2: 5类  → L3: 15+话题
L1: general (兜底/通用)            → L2: 4类  → L3: 5话题
```

### ⚡ 三阶段路由管道

```
┌──────────────┐   ┌──────────────┐   ┌──────────────────┐
│  预设精确匹配  │ → │  关键词正则   │ → │  LLM 三级分类     │
│  (0ms)       │   │  (0ms)       │   │  (5s 超时)       │
│              │   │              │   │                  │
│  "你好"      │   │  r"退货|退款" │   │  输出 JSON 结构   │
│  "转人工"    │   │  r"推荐.*"    │   │  {l1, l2, topic, │
│  等高频场景   │   │  等20+规则    │   │   candidates,    │
│              │   │              │   │   confidence}    │
└──────────────┘   └──────────────┘   └──────────────────┘
                                               │
                         ┌─────────────────────┴──────┐
                         │                            │
                    ┌────▼────┐                 ┌─────▼─────┐
                    │ 置信度   │                 │  超时/异常  │
                    │ 判 断   │                 │   → 关键词  │
                    └────┬────┘                 │     兜底   │
                         │                      └───────────┘
               ┌─────────┼─────────┐
               ▼         ▼         ▼
          ┌────────┐ ┌──────┐ ┌────────┐
          │ < 0.5  │ │0.5-0.8│ │ ≥ 0.8  │
          │ 兜底   │ │ 反问  │ │ 路由   │
          └────────┘ └──────┘ └────────┘
```

### 🧩 思维链推理 (Chain-of-Thought)

每个 Agent 在生成回答前，会经过完整的思维链推理过程：

1. **Query Rewriter** → 上下文补全、指代消解、实体提取、问题拆分
2. **Memory Recall** → 混合检索 RAG 知识 + 历史会话
3. **Chain-of-Thought** → 分步推理：理解意图 → 检索知识 → 制定回答策略 → 生成回答
4. **Tool Calling** → 按需调用外部工具（查订单、查物流等）
5. **Output Validation** → 自校验 + 检测错误标记
6. **Self-Correction** → 校验失败自动重试 (max 2次)

### 🔄 三层路径系统

每条请求根据意图类型走不同处理路径：

| 路径 | 延迟 | 适用场景 | 处理流程 |
|------|------|---------|---------|
| ⚡ **Fast** | ~100ms | 问候、感谢、告别、无法识别 | 预设匹配 → 直接回复，跳过Agent |
| 🔄 **Normal** | ~1s | 订单查询、商品推荐、比价 | 路由Agent → 工具调用 → 更新记忆 |
| 🛡️ **Full** | ~3s | 退货退款、投诉、数据分析 | Agent → 输出校验 → 自纠错 → 升级检测 |

### 🔐 智能升级检测 (Escalation Detection)

Agent 执行后自动检测是否需要转人工：

```
金额 > 300元  →  高价值退货，需人工审核
已签收退货    →  需人工处理
质量投诉      →  需人工介入
价保理赔      →  需人工审核
用户主动要求  →  转人工客服
Agent 输出含 "无法处理"  →  自动升级
```

---

## 🤖 12 个专业 Agent

| Agent | 职责 | 核心能力 | 处理路径 |
|-------|------|---------|---------|
| 🛍️ **Shopping Guide** | 售前导购 | 商品推荐、需求分析、搭配推荐 | Normal |
| 📦 **Order Agent** | 订单管理 | 查单、改单、取消、物流跟踪、催单 | Normal |
| 🔄 **After Sale** | 售后处理 | 退货、退款、换货、维修、价保、补发 | Full |
| 💰 **Price Compare** | 价格对比 | 跨平台比价、凑单、优惠券查找 | Normal |
| 📝 **Content Review** | 内容审核 | 商品审核、评价审核、违规检测 | Full |
| ✅ **Quality Check** | 质量检测 | 客服质检、质检报告 | Full |
| 📊 **Data Analysis** | 数据分析 | 销售分析、用户画像、库存分析、流量分析 | Full |
| 🛡️ **Risk Control** | 风险控制 | 异常检测、反欺诈、风险预警 | Full |
| 💁 **Customer Service** | 客服接待 | 政策咨询、发票、会员、账号、地址管理 | Full |
| ⭐ **Review Agent** | 评价管理 | 评价分析、口碑监控 | Normal |
| 🧠 **Strategy Agent** | 战略分析 | 促销策略、定价建议、推荐策略 | Full |
| 🤖 **General Agent** | 通用助手 | 兜底处理、综合对话、无法识别 | Fast |

---

## 🛠️ 技术栈

### AI 框架
```
LangChain 0.3+          →  LLM 编排框架
LangGraph 0.2+          →  有向图状态机（Agent 工作流）
LangGraph Checkpoint    →  断点续传、人机交互暂停
```

### 后端服务
```
FastAPI 0.110+          →  异步 Web 框架（SSE 流式推送）
Pydantic 2.0+           →  数据校验 & 配置管理
Uvicorn                 →  ASGI 服务器
Python-JOSE + Passlib   →  JWT 认证 + 密码哈希
```

### 数据存储
```
ChromaDB 0.5+           →  向量数据库（长期记忆）
Redis 5.0+              →  缓存 & 会话管理
BM25                    →  关键词检索（混合搜索）
SQLite                  →  飞轮数据持久化
```

### 工具 & 服务
```
HTTPX                  →  异步 HTTP 客户端
Docker Compose         →  容器化部署
```

---

## 🚀 快速启动

### 前置条件

| 组件 | 版本 |
|------|------|
| Python | ≥ 3.11 |
| Redis | ≥ 5.0 |
| Docker (可选) | ≥ 20.10 |

### 1️⃣ 安装依赖

```bash
pip install -r requirements.txt
```

### 2️⃣ 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入 LLM API Key 等配置
```

### 3️⃣ 启动 Redis（必须）

```bash
docker run -d -p 6379:6379 redis:7
```

或通过 Docker Compose 一键启动：

```bash
docker-compose up -d
```

### 4️⃣ 导入知识库

```bash
python scripts/seed_knowledge.py   # 导入 RAG 知识（商品、政策、FAQ等）
python scripts/seed_products.py    # 导入商品数据库
```

### 5️⃣ 启动服务

```bash
python main.py
```

API 服务默认监听 `http://localhost:8000`，访问 `http://localhost:8000/` 进入对话界面。

---

## 📁 项目结构

```
多模态电商助手/
│
├── app/                              # 🔧 核心应用
│   ├── agents/                       #   🤖 Agent 定义（12个）
│   │   ├── shopping_guide_agent/     #     售前导购
│   │   │   ├── config.py             #       Agent 配置
│   │   │   ├── system.md             #       System Prompt（思维链）
│   │   │   └── tools.py              #       工具注册
│   │   ├── order_agent/              #     订单管理
│   │   ├── after_sale_agent/         #     售后处理
│   │   ├── price_compare_agent/      #     价格对比
│   │   ├── content_review_agent/     #     内容审核
│   │   ├── quality_check_agent/      #     质量检测
│   │   ├── data_analysis_agent/      #     数据分析
│   │   ├── risk_control_agent/       #     风险控制
│   │   ├── customer_service_agent/   #     客服接待
│   │   ├── review_agent/             #     评价管理
│   │   ├── strategy_agent/           #     战略分析
│   │   └── general_agent/            #     通用助手
│   │
│   ├── graph/                        #   ⛓️ LangGraph 工作流
│   │   ├── nodes/                    #     流程节点
│   │   │   ├── intent_router.py      │       🌲 三级意图路由
│   │   │   ├── query_rewriter.py     │       🧠 查询改写 + 思维链
│   │   │   ├── check_memory.py       │       💾 记忆加载
│   │   │   ├── update_memory.py      │       💾 记忆更新
│   │   │   ├── self_correct.py       │       🔄 自纠错
│   │   │   ├── validate_output.py    │       ✅ 输出校验
│   │   │   ├── human_handoff.py      │       👤 转人工
│   │   │   ├── summarize.py          │       📝 会话摘要
│   │   │   └── should_continue.py    │       ⏹️ 结束判断
│   │   ├── router/                   │     🗺️ 意图分类清单
│   │   │   └── intents.py            │       36 L2类目 + 80+ L3话题
│   │   ├── edges.py                  │     🔀 条件边路由（含升级检测+校验）
│   │   ├── graph.py                  │     📐 StateGraph 组装
│   │   ├── state.py                  │     📦 AgentState 定义
│   │   ├── tools.py                  │     🛠️ 全局工具注册
│   │   └── stream.py                 │     📡 SSE 流式推送
│   │
│   ├── memory/                       #   🧠 三级记忆系统
│   │   ├── redis_client.py           │     L1: 会话级短期记忆
│   │   ├── chroma_client.py          │     L3: 向量长期记忆
│   │   ├── bm25_index.py             │     L3: BM25 关键词索引
│   │   ├── hybrid_search.py          │     🔀 混合检索（向量+关键词）
│   │   ├── reranker.py               │     📊 重排精炼
│   │   └── rag.py                    │     📚 RAG 知识检索
│   │
│   ├── api/                          #   🌐 API 接口
│   │   ├── auth.py                   │     🔑 认证
│   │   ├── orders.py                 │     📦 订单查询
│   │   ├── digital_human.py          │     🎭 数字人
│   │   ├── voice.py                  │     🎵 语音
│   │   └── human.py                  │     👤 人工客服
│   │
│   ├── tools/                        #   🛠️ 工具集（15+工具）
│   │   ├── shopping.py               │     导购工具
│   │   ├── order.py                  │     订单工具
│   │   ├── aftersale.py              │     售后工具
│   │   ├── price.py                  │     比价工具
│   │   ├── data.py                   │     数据工具
│   │   ├── risk.py                   │     风控工具
│   │   └── ...                       │     更多...
│   │
│   ├── trace/                        #   🔍 全链路白盒追踪
│   │   └── __init__.py               │     TraceLogger (SSE实时推送)
│   ├── flywheel/                     #   🔄 数据飞轮
│   ├── config.py                     #   ⚙️ 配置管理
│   ├── llm.py                        #   🤖 LLM 客户端
│   ├── registry.py                   #   📋 Agent 注册中心
│   └── prompt.py                     #   📝 Prompt 管理
│
├── prompts/                          # 📝 Few-Shot 提示词
│   └── few_shot/                     #   12 个 Agent 的示例
│       ├── after_sale_agent/         │     example_1.yaml / example_2.yaml
│       ├── order_agent/              │     example_1.yaml / example_2.yaml
│       └── ...                       │     更多...
│
├── data/                             # 💾 数据
│   ├── rag_knowledge/                │   RAG 知识库（8类）
│   │   ├── 01_products.json          │     商品信息
│   │   ├── 02_policies.json          │     平台政策
│   │   ├── 03_faqs.json              │     常见问题
│   │   ├── 04_promotions.json        │     促销活动
│   │   ├── 05_service_guides.json    │     服务指南
│   │   ├── 06_shopping_guides.json   │     购物指南
│   │   ├── 07_platform_rules.json    │     平台规则
│   │   └── 08_categories.json        │     商品类目
│   └── products/                     │   商品数据库
│
├── scripts/                          # 📜 辅助脚本
│   ├── seed_knowledge.py             │   知识库导入
│   ├── seed_products.py              │   商品数据导入
│   └── analyze_flywheel.py           │   飞轮数据分析
│
├── main.py                           # 🚀 入口
├── requirements.txt
└── docker-compose.yml
```

---

## 🔌 API 接口

| 接口 | 说明 |
|------|------|
| `POST /chat` | 对话接口（流式 SSE / 非流式） |
| `POST /auth/login` | 用户登录 |
| `POST /auth/register` | 用户注册 |
| `GET /api/orders` | 查询订单 |
| `POST /api/digital-human` | 数字人交互 |
| `POST /api/voice/tts` | 语音合成 |
| `POST /api/human/transfer` | 转人工客服 |

---

## 🔐 系统设计亮点

| 设计 | 说明 |
|------|------|
| 🌲 **三级意图树** | 7个L1领域 × 36个L2类目 × 80+L3话题，全覆盖电商场景 |
| ⚡ **三阶段路由** | 预设(0ms) → 关键词(0ms) → LLM(5s超时)，逐级降级保底 |
| 🧠 **思维链推理** | Query Rewriter 指代消解 + CoT 分步推理 + 输出自校验 |
| 🔄 **自纠错循环** | 校验失败自动重试，max 2次，避免死循环 |
| 🔐 **智能升级** | 内置5条升级规则，自动检测并转人工 |
| 📡 **白盒追踪** | 14种事件类型，SSE 实时推送，前端可见完整推理过程 |
| 🧠 **混合记忆** | Redis(L1/L2) + ChromaDB(L3) + BM25 + Reranker 精排 |
| 🔀 **子问题链** | 复杂问题自动拆分，链式依次处理 |
| 💾 **数据飞轮** | 每次对话持久化到 SQLite，可分析优化 |

---

## 🧪 测试

```bash
# 意图路由测试
pytest tests/test_intent_router.py -v

# 工作流测试
pytest tests/test_graph.py -v

# 全部测试
pytest tests/ -v
```

---

## 📄 License

MIT

---

<div align="center">

**⭐ 如果这个项目对你有帮助，欢迎 Star！**

</div>
