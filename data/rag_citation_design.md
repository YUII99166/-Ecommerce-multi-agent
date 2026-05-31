# RAG 知识库引用方案

## 架构总览

```
用户 Query
    │
    ▼
HybridSearch（多路召回）
    ├── BM25 关键词检索（top 30）
    │     jieba 分词 + rank_bm25
    └── Vector 语义检索（top 30）
          ChromaDB + text-embedding-3-small
    │
    ▼
Merge + Re-ranker
    ├── SiliconFlow bge-reranker-v2-m3（优先）
    ├── DashScope gte-rerank-hybrid（备选）
    └── 加权 RRF 融合（兜底，vector 权重 0.7，BM25 权重 0.3）
    │
    ▼
Top-8 结果
    │
    ├── 编号 [1]..[8] 拼接为「【相关知识】」上下文
    ├── 引用元数据（ref / title / doc_id / content / category / score）
    ├── SystemMessage 指令："引用时在句末标注 [N]"
    │
    ▼
LLM 生成回答
    │  例：「7天内支持无理由退货[1]。质量问题可在15天内申请[2]。」
    ▼
前端渲染
    ├── regex 匹配 [N] → 蓝色上标，hover 显示标题
    ├── 点击上标 → 滚动定位来源卡片并展开全文
    └── 底部来源面板（可折叠），可查看完整原文
```

## 检索流程

### 1. 多路召回

| 路 | 方法 | 召回量 | 特点 |
|----|------|--------|------|
| BM25 | jieba 分词 + rank_bm25 | top 30 | 关键词精确匹配，适合商品名/政策条款 |
| Vector | ChromaDB + text-embedding-3-small | top 30 | 语义相似度，适合同义改写/模糊查询 |

### 2. 融合策略

#### 加权 RRF（兜底，无 API reranker 时使用）

```
score(d) = w_vector × RRF_vector(d) + w_bm25 × RRF_bm25(d)

RRF(d) = Σ 1/(k + rank_i(d))
k = 60（默认 RRF 常数）
w_vector = 0.7
w_bm25 = 0.3
```

权重说明：语义检索在电商场景下泛化能力更强（"怎么退"→退货政策），因此给予更高权重。

#### API Re-ranker（优先）

- **SiliconFlow** `BAAI/bge-reranker-v2-m3`：返回 relevance_score ∈ [0,1]
- **DashScope** `gte-rerank-hybrid`：同上

有 API key 时自动使用，失败时降级为本地 CrossEncoder 或加权 RRF。

### 3. 置信度阈值

| 场景 | 阈值 | 说明 |
|------|------|------|
| API Re-ranker | min_score ≥ 0.3 | relevance_score ∈ [0,1]，低于 0.3 的结果不展示引用 |
| RRF 融合 | 无阈值 | 分数为相对值，保留 top-8 |

低于阈值的结果仍可作为隐式上下文供 LLM 参考，但不展示 `[N]` 角标和来源卡片。

## LLM 引用标注

通过 SystemMessage 向 LLM 注入引用指令：

```
当回答引用上方【RAG 相关知识】中的内容时，请在句末标注对应的 [N] 标记。
例如：
  根据平台规定，7天内支持无理由退货[1]。
  如果同时引用多条，用逗号分隔：[1][2] 或 [1,2]。
不引用知识时无需标注。
```

不强制要求每句都标，由 LLM 根据上下文自由判断。

## 前端渲染

### 角标（[N] → Superscript）

- 蓝色背景圆角标签，垂直居上
- Hover 显示 tooltip（来源标题）
- 点击滚动到底部来源卡片位置

### 来源面板

- 折叠状态：显示「来源 (N)」折叠条
- 展开状态：卡片列表，每张显示 `[N]` 编号 + 标题 + 分类标签
- 点击卡片展开完整原文（全文未截断）

## 配置项

```python
# 检索
reranker_provider: str = "local"       # siliconflow / dashscope / local
rerank_min_score: float = 0.3          # 置信度阈值
hybrid_vector_weight: float = 0.7      # 向量召回权重
hybrid_bm25_weight: float = 0.3        # BM25 召回权重
hybrid_top_k: int = 8                  # 最终返回结果数
hybrid_bm25_k: int = 30                # BM25 召回量
hybrid_vector_k: int = 30              # 向量召回量
```

## 与 Perplexity 方案对比

| 维度 | Perplexity | 本项目 |
|------|-----------|--------|
| 检索方式 | 全文索引 + 向量 | BM25 + 向量 + 重排序 |
| 引用颗粒度 | 片段级 | 片段级 |
| 角标格式 | [N] | [N] |
| 来源展示 | 底部 source panel | 可折叠来源卡片，点击展开全文 |
| 置信度过滤 | 有 | 有（≥ 0.3） |
| 权重偏好 | 语义优先 | 语义 0.7 / 关键词 0.3 |
