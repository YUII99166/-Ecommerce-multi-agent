# 电商助手多Agent系统 — 代码审查

> 审查日期：2026-05-22
> 审查基准：对比 [架构设计文档](../电商助手多Agent系统_架构设计.md) Phase 1 定义

---

## 审查结论

整体骨架方向正确，结构清晰。三个问题需要处理：

- **P0** — 实际 bug，骨架走一遍必崩
- **P1** — 骨架有断口，架构文档画了但没接
- **P2** — 骨架站稳后填

---

## P0 — 必须修（运行时崩溃）

### 1. self_correct 消息类型错误

**文件**：`app/graph/nodes/self_correct.py:16`

**问题**：向 `list[BaseMessage]` 中追加了普通 `dict`：

```python
messages.append({
    "role": "system",
    "content": f"...{feedback}...",
})
```

下游 `summarize.py:25` 遍历 `m.type` 时，dict 没有 `.type` 属性，抛出 `AttributeError`。

**触发路径**：`validate_output` 判负 → `self_correct` → 回 Agent 重新回答 → 最终走到 `summarize` → `m.type` 崩溃。

**修复**：改用 `SystemMessage`：

```python
from langchain_core.messages import SystemMessage

messages.append(SystemMessage(content=f"...{feedback}..."))
```

---

## P1 — 骨架断口（图结构不完整）

### 2. should_continue → intent_router 回边缺失

**文件**：`app/graph/graph.py:128-135`

**现状**：

```
should_continue → update_memory → END
                → END（need_more_info 无路可走）
```

**架构文档要求**（第 222-228 行）：

```
should_continue
  ├── done → update_memory → END
  └── need_more_info → intent_router ← 无此边
```

这条回边是多轮协作的核心路径——子 Agent 判断还需要其他信息时，能绕回 intent_router 重新分发。Phase 1 图设计就有这条边，但实现没接。

**修复**：`graph.py` 补一条条件边，`edges.py:route_from_continue` 已经返回 `"END"` / `"update_memory"`，但 intent_router 分支没有对应的 edge 目标。

---

## P2 — 骨架站稳后填

### 3. validate_output 无 try/except

**文件**：`app/graph/nodes/validate_output.py:39`

```python
result = json.loads(raw)  # LLM 输出脏 JSON 时崩溃
```

LLM 偶尔输出非 JSON 或 markdown fence 没清干净，直接抛 `json.JSONDecodeError`。

### 4. intent_router Phase 比较用字符串

**文件**：`app/graph/router/intents.py:90`

```python
if CURRENT_PHASE < intent_phase:  # 字符串比较
```

`"phase10" < "phase2"` 为 True（字典序）。当前只到 phase4 不会触发，但技术上不正确。

### 5. ChromaDB 端口配置不一致

| 来源 | 端口 |
|------|------|
| `docker-compose.yml` | 8001（host : container 8000） |
| `app/config.py` 默认值 | 8001 |
| `.env.example` | **8000** |

照着 `.env.example` 配置就连不上。

### 6. 提示词全部硬编码

架构文档第 1283-1312 行要求 prompt 外置到 `prompts/` 目录，当前全部写死在 `.py` 文件里。不影响运行，但 Phase 2 扩 Agent 时会越来越难维护。

### 7. auth/ 和 api/ 空目录

架构文档 Phase 1 P1 项（JWT + WebSocket），当前是空文件，骨架阶段正常。

---

## 架构文档 vs 当前代码的意图分类差异

架构文档 Phase 1 L1 设计为 4 类，当前代码实现了 7 类。差异本身不是问题，建议文档同步更新。

| 架构文档 | 当前代码 |
|----------|----------|
| buyer | shopping / after_service / customer_service / complaint |
| order | order |
| operation | operation |
| general | general |

---

## 路径检查清单

```
P0 ── self_correct.py 类型错误               → 改 SystemMessage
P1 ── should_continue → intent_router 回边    → 补 edges + graph.py
P2 ── validate_output json.loads 无保护        → 加 try/except
P2 ── CURRENT_PHASE 字符串比较                → 解析为整数比较
P2 ── .env.example CHROMA_PORT=8000            → 改为 8001
P2 ── prompt 硬编码                            → Phase 2 前外置
骨架 ── auth/ api/ 空                          → Phase 1 站稳后填
```
