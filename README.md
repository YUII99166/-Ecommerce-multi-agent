<div align="center">

# 🛒 多模态电商助手 — Multi-Agent 系统

### *LangGraph 驱动的智能电商多智能体协作平台*

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat&logo=python)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2-1C3C3C?style=flat&logo=langchain)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110-009688?style=flat&logo=fastapi)
![ChromaDB](https://img.shields.io/badge/ChromaDB-0.5-FC6E6E?style=flat)
![Redis](https://img.shields.io/badge/Redis-5.0-DC382D?style=flat&logo=redis)

**12 个专业 Agent 协同 · 三级意图路由 · 全链路可观测**

</div>

---

## 📋 项目概述

多模态电商助手是一个基于 **LangGraph StateGraph** 构建的**多智能体协作平台**，专为电商场景设计。系统通过 **12 个专业 Agent** 协同工作，覆盖售前咨询、订单管理、售后服务、风险控制等全链路业务。

### 🎯 核心能力

| 能力 | 说明 |
|------|------|
| 🧠 **多 Agent 协作** | 12 个垂直领域 Agent，各司其职 |
| 🔀 **三级意图路由** | L1 领域 → L2 类目 → L3 话题，精准分发 |
| 🔄 **Agent 间升级** | 自动检测边界，无缝升级到更合适的 Agent |
| 💾 **混合记忆** | Redis 短期记忆 + ChromaDB 长期记忆 + BM25 混合检索 |
| 📊 **全链路追踪** | 完整 Trace 系统，每条请求可追溯 |
| 🛡️ **内置风控** | 风险检测 Agent 实时拦截异常行为 |

---

## 🧩 系统架构

```
用户输入
   │
   ▼
┌──────────────┐
│  Query       │  ← 查询改写 + 上下文增强
│  Rewriter    │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│  Intent      │  ← 三级意图路由
│  Router      │      L1: 售后/售前/订单/通用...
└──────┬───────┘      L2: 退货/退款/换货...
       │               L3: 具体商品/政策...
       ▼
┌──────────────────────────────────────────┐
│          12 个专业 Agent                  │
│                                          │
│  售前引导   订单管理   售后处理   价格对比 │
│  内容审核   质量检测   数据分析   风险控制 │
│  客户服务   评价管理   战略分析   通用助手 │
│                                          │
└──────────┬───────────────┬───────────────┘
           │               │
           ▼               ▼
     ┌──────────┐   ┌──────────┐
     │ 工具调用  │   │ 知识检索  │
     │ (Tool)   │   │  (RAG)   │
     └──────────┘   └──────────┘
           │               │
           ▼               ▼
     ┌──────────────────────────┐
     │     记忆系统 Memory      │
     │  Redis + Chroma + BM25   │
     └──────────────────────────┘
```

---

## 🤖 12 个专业 Agent

| Agent | 职责 | 核心能力 |
|-------|------|---------|
| 🛍️ **Shopping Guide** | 售前导购 | 商品推荐、需求分析、对比导购 |
| 📦 **Order Agent** | 订单管理 | 查单、改单、取消、物流跟踪 |
| 🔄 **After Sale** | 售后处理 | 退货、退款、换货、补偿 |
| 💰 **Price Compare** | 价格对比 | 比价、降价提醒、优惠策略 |
| 📝 **Content Review** | 内容审核 | 评论审核、违规检测 |
| ✅ **Quality Check** | 质量检测 | 商品质量评估、鉴定 |
| 📊 **Data Analysis** | 数据分析 | 销售分析、用户画像 |
| 🛡️ **Risk Control** | 风险控制 | 异常检测、欺诈识别 |
| 💁 **Customer Service** | 客服接待 | 投诉处理、情绪安抚 |
| ⭐ **Review Agent** | 评价管理 | 评价分析、口碑监控 |
| 🧠 **Strategy Agent** | 战略分析 | 业务策略、运营建议 |
| 🤖 **General Agent** | 通用助手 | 兜底处理、综合对话 |

---

## 🛠️ 技术栈

### AI 框架
```
LangChain 0.3+      →   LLM 编排框架
LangGraph 0.2+      →   有向图状态机（Agent 工作流）
LangChain-OpenAI    →   OpenAI / 兼容 API 接入
```

### 后端服务
```
FastAPI 0.110+      →   异步 Web 框架
Pydantic 2.0+       →   数据校验 & 配置管理
Uvicorn             →   ASGI 服务器
```

### 数据存储
```
ChromaDB 0.5+       →   向量数据库（长期记忆）
Redis 5.0+          →   缓存 & 会话管理
BM25                →   关键词检索（混合搜索）
```

### 工具 & 服务
```
HTTPX               →   异步 HTTP 客户端
Python-JOSE         →   JWT 认证
Passlib + bcrypt    →   密码哈希
Docker Compose      →   容器化部署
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
python scripts/seed_knowledge.py   # 导入 RAG 知识
python scripts/seed_products.py    # 导入商品数据
```

### 5️⃣ 启动服务

```bash
python main.py
```

API 服务默认监听 `http://localhost:8000`。

---

## 📁 项目结构

```
多模态电商助手/
│
├── app/                           # 🔧 核心应用
│   ├── agents/                    #   Agent 定义（12个）
│   │   ├── shopping_guide_agent/  #     售前导购
│   │   ├── order_agent/           #     订单管理
│   │   ├── after_sale_agent/      #     售后处理
│   │   ├── price_compare_agent/   #     价格对比
│   │   ├── content_review_agent/  #     内容审核
│   │   ├── quality_check_agent/   #     质量检测
│   │   ├── data_analysis_agent/   #     数据分析
│   │   ├── risk_control_agent/    #     风险控制
│   │   ├── customer_service_agent/#     客服接待
│   │   ├── review_agent/          #     评价管理
│   │   ├── strategy_agent/        #     战略分析
│   │   └── general_agent/         #     通用助手
│   ├── graph/                     #   LangGraph 工作流
│   │   ├── nodes/                 #     流程节点
│   │   ├── router/                #     意图路由
│   │   ├── state.py               #     状态定义
│   │   ├── graph.py               #     图组装
│   │   ├── edges.py               #     边逻辑
│   │   ├── tools.py               #     工具注册
│   │   └── stream.py              #     流式输出
│   ├── memory/                    #   🧠 记忆系统
│   │   ├── redis_client.py        #     短期记忆
│   │   ├── chroma_client.py       #     向量记忆
│   │   ├── hybrid_search.py       #     混合搜索
│   │   ├── bm25_index.py          #     关键词索引
│   │   └── rag.py                 #     RAG 检索
│   ├── api/                       #   API 接口
│   │   ├── auth.py                #     认证
│   │   ├── orders.py              #     订单查询
│   │   ├── digital_human.py       #     数字人
│   │   ├── voice.py               #     语音
│   │   └── human.py               #     人工客服
│   ├── tools/                     #   🛠️ 工具集
│   │   ├── shopping.py            #     导购工具
│   │   ├── order.py               #     订单工具
│   │   ├── aftersale.py           #     售后工具
│   │   ├── price.py               #     比价工具
│   │   ├── data.py                #     数据工具
│   │   ├── risk.py                #     风控工具
│   │   └── ...                    #     更多...
│   ├── services/                  #   外部服务集成
│   ├── trace/                     #   链路追踪
│   ├── config.py                  #   配置管理
│   ├── llm.py                     #   LLM 客户端
│   ├── registry.py                #   Agent 注册中心
│   └── prompt.py                  #   Prompt 管理
│
├── prompts/                       # 📝 Few-Shot 提示词
│   └── few_shot/                  #   每个 Agent 的示例
│
├── data/                          # 💾 数据
│   ├── products/                  #   商品数据
│   └── rag_knowledge/             #   RAG 知识库
│
├── scripts/                       # 📜 辅助脚本
├── tests/                         # 🧪 测试
├── static/                        # 🖥️ 前端静态文件
├── main.py                        # 🚀 入口
├── requirements.txt
└── docker-compose.yml
```

---

## 🔌 API 接口

| 接口 | 说明 |
|------|------|
| `POST /chat` | 对话接口（流式/非流式） |
| `POST /auth/login` | 用户登录 |
| `POST /auth/register` | 用户注册 |
| `GET /api/orders` | 查询订单 |
| `POST /api/digital-human` | 数字人交互 |
| `POST /api/voice/tts` | 语音合成 |
| `POST /api/human/transfer` | 转人工客服 |

---

## 🧪 测试

```bash
# 运行意图路由测试
pytest tests/test_intent_router.py -v

# 运行工作流测试
pytest tests/test_graph.py -v

# 运行全部测试
pytest tests/ -v
```

---

## 📄 License

MIT

---

<div align="center">

**⭐ 如果这个项目对你有帮助，欢迎 Star！**

</div>
