"""registry — Agent 注册表

所有 Agent 的配置在此定义，图节点从 registry 自动生成。

新增 Agent 只需在此加一条记录。
提示词优先从 app/agents/{name}/system.md + prompts/few_shot/{name}/*.yaml 加载。
"""

from pathlib import Path
from functools import lru_cache
import asyncio
import json

from langgraph.prebuilt import create_react_agent

from app.llm import llm
from langchain_core.messages import SystemMessage

from app.graph.state import AgentState
from app.graph.stream import get_queue, push_trace

from app.trace import get_trace
from app.trace.patch import patch_all_agent_tools

# ─── Prompt 加载 ────────────────────────────────


@lru_cache(maxsize=16)
def _load_system_prompt(name: str) -> str:
    """从 app/agents/{name}/system.md 加载，不存在则返回空"""
    md = Path(__file__).parent / "agents" / name / "system.md"
    if md.exists():
        return md.read_text(encoding="utf-8")
    return ""


@lru_cache(maxsize=16)
def _load_few_shot(name: str) -> list[dict]:
    """从 prompts/few_shot/{name}/*.yaml 加载示例"""
    import yaml

    few_shot_dir = Path(__file__).parent.parent / "prompts" / "few_shot" / name
    if not few_shot_dir.exists():
        return []

    examples = []
    for yaml_file in sorted(few_shot_dir.glob("*.yaml")):
        try:
            with open(yaml_file, encoding="utf-8") as f:
                examples.append(yaml.safe_load(f))
        except Exception:
            continue
    return examples


def _format_few_shot(examples: list[dict]) -> str:
    """将 few-shot 示例格式化为 prompt 文本"""
    if not examples:
        return ""
    lines = ["", "## 参考示例", ""]
    for i, ex in enumerate(examples, 1):
        lines.append(f"示例 {i}：")
        lines.append(f"用户：{ex['input']}")
        if ex.get("reasoning"):
            lines.append("思考步骤：")
            for step in ex["reasoning"]:
                lines.append(f"  {step}")
        lines.append(f"回答：{ex['output']}")
        lines.append("")
    return "\n".join(lines)


def _build_agent_prompt(name: str, rag_context: str = "") -> str:
    """构建最终 system prompt = system.md + few-shot + 相关知识（可选）"""
    md = _load_system_prompt(name)
    if not md:
        return f"你是 {name}，电商平台的 AI 助手。请基于对话上下文回答用户问题。"
    examples = _format_few_shot(_load_few_shot(name))
    result = md + examples
    if rag_context:
        result += "\n\n" + rag_context
    # 通用输出格式指令：所有 Agent 统一纯文本输出，禁用 Markdown
    result += "\n\n## 通用输出格式\n回复必须使用纯文本，禁止 Markdown 语法（不要用 ** * # ` --- ### ==== 等符号）。"
    return result


# ─── Markdown 清理 ───────────────────────────────

import re


def _strip_markdown(text: str) -> str:
    """剥离残留的 Markdown 符号，确保输出为纯文本"""
    if not text:
        return text
    # 代码块: ```...``` → 取内部文本
    text = re.sub(r'```[\s\S]*?```', '', text)
    # 行内代码: `text` → text
    text = re.sub(r'`([^`]+)`', r'\1', text)
    # 图片: ![alt](url) → 空
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
    # 链接: [text](url) → text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    # 加粗/斜体: ***text*** / **text** / *text* → text (优先处理3个的)
    text = re.sub(r'\*\*\*(.+?)\*\*\*', r'\1', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    # 标题: #/##/### 开头 → 去掉井号和空格
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    # 分割线: --- 独立成行 → 删除
    text = re.sub(r'\n\s*[-_*]{3,}\s*\n', '\n', text)
    # 清理多余空行
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


# ─── Agent 超时 ────────────────────────────────

AGENT_TIMEOUT_SECONDS = 60  # 单个 Agent 最大执行时间（含 ReAct 多轮工具调用）


# ─── Agent 配置 ─────────────────────────────────

AGENT_REGISTRY: dict[str, dict] = {
    # ── Phase 1 ──
    "general_agent": {
        "label": "兜底闲聊",
        "type": "react",
    },
    "order_agent": {
        "label": "订单助手",
        "type": "react",
    },
    "customer_service_agent": {
        "label": "客服助手",
        "type": "react",
    },
    # ── Phase 2 ──
    "shopping_guide_agent": {
        "label": "导购助手",
        "type": "react",
    },
    "after_sale_agent": {
        "label": "售后助手",
        "type": "react",
    },
    "review_agent": {
        "label": "评价助手",
        "type": "react",
    },
    # ── Phase 3 ──
    "data_analysis_agent": {
        "label": "数据分析助手",
        "type": "react",
    },
    "quality_check_agent": {
        "label": "质检助手",
        "type": "react",
    },
    "strategy_agent": {
        "label": "运营策略助手",
        "type": "react",
    },
    # ── Phase 4 ──
    "price_compare_agent": {
        "label": "比价助手",
        "type": "react",
    },
    "risk_control_agent": {
        "label": "风控助手",
        "type": "react",
    },
    "content_review_agent": {
        "label": "内容审核助手",
        "type": "react",
    },
}


def _last_user_text(state: AgentState) -> str:
    """提取检索 query：优先使用 rewritten_query，兜底取最后一条用户消息"""
    rewritten = state.get("rewritten_query", "")
    if rewritten:
        return rewritten[:200]
    msgs = state.get("messages", [])
    for m in reversed(msgs):
        if hasattr(m, "type") and m.type == "human":
            return m.content[:200] if isinstance(m.content, str) else str(m.content)[:200]
    return ""


def _build_rag_context(state: AgentState) -> tuple[str, list]:
    """调用 HybridSearch 检索并格式化为上下文文本块，同时返回引用元数据。

    Returns:
        (context_text, citations)
        context_text: 带 [N] 编号的上下文文本（不可引用的结果无编号）
        citations: [{"ref": 1, "title": ..., "doc_id": ..., "content": ..., "category": ...}, ...]
                   仅包含可引用结果（citable=True）
    """
    query = _last_user_text(state)
    if not query:
        return "", []
    from app.memory.hybrid_search import get_hybrid_search
    results = get_hybrid_search().search(query, top_k=8)
    if not results:
        return "", []
    lines = ["【相关知识】"]
    citations = []
    ref = 0
    for r in results:
        meta = r.get("metadata", {})
        title = meta.get("title", r["id"])
        cat = meta.get("category", "通用")
        content = r["content"]
        if r.get("citable", True):
            ref += 1
            lines.append(f"[{ref}] {title} — {content[:200]}")
            citations.append({
                "ref": ref,
                "title": title,
                "doc_id": r["id"],
                "content": content,
                "category": cat,
            })
        else:
            lines.append(f"{title} — {content[:200]}")
    return "\n".join(lines), citations


# ─── 子图执行 ────────────────────────────────


def _inject_rag_context(state: AgentState) -> AgentState:
    """计算 RAG context 并通过 SystemMessage 注入到 messages 中"""
    # Fast path 不需要额外上下文（打招呼/告别等）
    if state.get("path_level") == "fast":
        return state

    msgs = list(state.get("messages", []))
    idx = -1
    for i in reversed(range(len(msgs))):
        if hasattr(msgs[i], "type") and msgs[i].type == "human":
            idx = i
            break

    # 构造统一的上下文指令块（取代分散的 SystemMessage）
    ctx_lines = []
    intent = state.get("intent") or "?"
    confidence = state.get("intent_confidence", 0.0)
    rewritten = state.get("rewritten_query", "")
    if intent and intent != "?":
        ctx_lines.append(f"识别意图：{intent}（{confidence:.0%}）")
    if rewritten:
        ctx_lines.append(f"用户原始查询已改写为：{rewritten}")

    rag_ctx, citations = _build_rag_context(state)
    if rag_ctx:
        state = {**state, "rag_context": rag_ctx, "rag_citations": citations}
        ctx_lines.append(rag_ctx)
        idx += 1

    if ctx_lines:
        combined = "\n".join(ctx_lines)
        combined_msg = SystemMessage(content=f"【上下文信息】\n{combined}")
        if idx >= 0:
            msgs.insert(idx, combined_msg)
            idx += 1
        else:
            msgs.append(combined_msg)

        # 引用指令（仅在有可引用知识时添加）
        if rag_ctx:
            citation_note = SystemMessage(content="""引用上方知识时在句末标注 [N] 标记，例如：
  根据平台规定，7天内支持无理由退货[1]。
用纯文本，不要用 Markdown。""")
            msgs.insert(idx, citation_note)

    return {**state, "messages": msgs}


async def _run_subgraph(state: AgentState, subgraph, name: str) -> dict:
    """调用 create_react_agent 子图，流式输出 token（批量推送减少 asyncio 开销）。"""
    queue = get_queue()
    tokens = []
    final_state = None
    token_buf = []  # 批量缓冲

    async def _flush(force: bool = False):
        """将 token_buf 中的内容批量推送到 SSE 队列"""
        nonlocal token_buf
        if not token_buf:
            return
        batch = "".join(token_buf)
        token_buf = []
        if queue is not None:
            await queue.put(("token", batch))

    async def _iterate() -> None:
        nonlocal final_state
        async for event in subgraph.astream_events(state, version="v2"):
            evt = event.get("event", "")

            if evt == "on_chat_model_stream":
                chunk = event.get("data", {}).get("chunk", {})
                content = chunk.content or "" if hasattr(chunk, "content") else ""
                if content:
                    tokens.append(content)
                    token_buf.append(content)
                    # 每 8 个 token 批量推送一次（减少 asyncio.Queue.put 调用 8 倍）
                    if len(token_buf) >= 8:
                        await _flush()

            elif evt == "on_chain_end":
                output = event.get("data", {}).get("output", {})
                if isinstance(output, dict) and "messages" in output:
                    final_state = output

    try:
        await asyncio.wait_for(_iterate(), timeout=AGENT_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        from app.logger import log
        log.warning("agent timeout  name=%s  timeout=%ss", name, AGENT_TIMEOUT_SECONDS)
        token_buf.append(f"\n\n[系统：{name} 执行超时，请重试或简化问题]")
    finally:
        # 刷新剩余 token
        await _flush()

    if queue is not None:
        await queue.put(("agent_done", name))

    msgs = (final_state or {}).get("messages", state.get("messages", []))
    output = ""
    for m in reversed(msgs):
        if hasattr(m, "type") and m.type == "ai":
            output = m.content[:2000] if isinstance(m.content, str) else str(m.content)[:2000]
            break

    # 提取工具返回的结构化数据（订单卡片等）
    structured = []
    for m in msgs:
        if hasattr(m, "type") and m.type == "tool" and m.content:
            try:
                data = json.loads(m.content) if isinstance(m.content, str) else m.content
                if isinstance(data, dict) and "order_id" in data:
                    structured.append(data)
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and "order_id" in item:
                            structured.append(item)
            except (json.JSONDecodeError, TypeError):
                pass

    # 追加引用卡片
    citations = state.get("rag_citations", [])
    if citations:
        for c in citations:
            structured.append({"type": "citation", **c})

    return {"messages": msgs, "agent_output": _strip_markdown(output), "structured_data": structured}


_CONFIDENCE_SHOW = {
    "after_sale_agent": "return_goods",
    "shopping_guide_agent": "product_recommend",
    "order_agent": "order_query",
}


def _format_candidates(state: AgentState) -> str:
    """格式化意图候选分布"""
    candidates = state.get("intent_candidates", [])
    if candidates:
        parts = []
        for c in candidates:
            intent = c.get("intent", "?")
            conf = float(c.get("confidence", 0.0))
            parts.append(f"{intent}({conf:.0%})")
        return " | ".join(parts)
    # 兜底：只有主置信度
    conf = state.get("intent_confidence", 0.0)
    if conf > 0:
        return f"{state.get('intent', '?')}({conf:.0%})"
    return ""


def _format_confidence_text(state: AgentState) -> str:
    """格式化置信度文本，供 frontend meta 区使用"""
    candidates = state.get("intent_candidates", [])
    if candidates:
        top = candidates[0]
        conf = float(top.get("confidence", 0.0))
        return f"{conf:.0%}"
    conf = state.get("intent_confidence", 0.0)
    if conf > 0:
        return f"{conf:.0%}"
    return ""


# ─── 输出内容校验 ─────────────────────────────


_OFFTOPIC_PATTERNS = [
    "核心思想", "核心逻辑", "核心原理",
    "第一层", "第二层", "第三层", "第四层", "第五层", "第六层",
    "综上所述", "总结一下", "核心总结",
]


def _detect_offtopic(output: str) -> bool:
    """检测输出是否包含教程/指南/原理说明类无关内容"""
    if not output:
        return False
    for pat in _OFFTOPIC_PATTERNS:
        if pat in output:
            return True
    # 长段落检测：超过 300 字的连续段落且含技术说明风格
    paragraphs = output.split("\n\n")
    for p in paragraphs:
        p = p.strip()
        if len(p) > 300 and ("：" in p or "。" in p):
            sentences = [s for s in p.replace("。", "．").split("．") if s.strip()]
            if len(sentences) >= 5:
                return True
    return False


_MAX_RETRY = 1


def make_agent_executor(name: str):
    """创建 Agent 执行函数（由 graph.py 在构建图时调用）

    包装轨迹：
      1. agent_start trace
      2. 工具调用 trace（patch）
      3. token 流式输出 + 中间状态 push
      4. agent_output / agent_done trace
    """
    config = AGENT_REGISTRY[name]
    tools_mod = __import__(f"app.agents.{name}.tools", fromlist=["AGENT_TOOLS"])
    tools = tools_mod.AGENT_TOOLS

    # 给工具包装 trace 日志（始终包装，wrapper 内部在运行时通过 get_trace() 获取当前请求的 logger）
    patched_tools = patch_all_agent_tools(list(tools), name)

    if config["type"] == "react":
        base_prompt = _build_agent_prompt(name)
        subgraph = create_react_agent(
            model=llm,
            tools=patched_tools,
            prompt=base_prompt,
            name=name,
        )

        async def executor(state: AgentState) -> dict:
            trace = get_trace()
            if trace:
                trace.agent_start(name)
            try:
                state = _inject_rag_context(state)
                result = await _run_subgraph(state, subgraph, name)
                # 输出内容校验：检测到教程/指南类无关内容时自动修正
                output = result.get("agent_output", "")
                if output and _detect_offtopic(output):
                    from app.logger import log
                    log.warning("offtopic detected  agent=%s  retrying", name)
                    # 取用户最后一条消息
                    user_query = _last_user_text(state) or "用户问题"
                    from langchain_core.messages import SystemMessage
                    corrected_state = {**state}
                    corrected_msgs = list(corrected_state.get("messages", []))
                    corrected_msgs.append(SystemMessage(content=(
                        "注意：你之前的回复包含了教程/指南类无关内容。"
                        "请重新回答，只回复与用户问题直接相关的内容，不要扩展话题。"
                        f"用户的问题是：{user_query}"
                    )))
                    corrected_state["messages"] = corrected_msgs
                    result = await _run_subgraph(corrected_state, subgraph, name)
                result["confidence_text"] = _format_confidence_text(state)
                output = result.get("agent_output", "")
                if trace:
                    trace.agent_output(name, output)
                    trace.agent_done(name)
                return result
            except Exception as e:
                if trace:
                    trace.error(name, str(e))
                    trace.agent_done(name)
                raise

        return executor

    elif config["type"] == "simple":
        async def executor(state: AgentState) -> dict:
            """单次 LLM 调用，支持流式输出"""
            trace = get_trace()
            if trace:
                trace.agent_start(name)

            messages = state.get("messages", [])
            rag_ctx, citations = _build_rag_context(state) if state.get("path_level") != "fast" else ("", [])
            citation_note = ""
            if rag_ctx:
                rag_ctx = f"【相关知识】\n{rag_ctx}"
                citation_note = "\n\n引用以上知识时请在句末标注 [N] 标记，如 [1] 或 [1,2]。不引用则无需标注。"
            full_prompt = _build_agent_prompt(name, rag_ctx + citation_note)
            queue = get_queue()
            chunks = []

            async def _simple_stream() -> None:
                async for chunk in llm.astream([
                    {"role": "system", "content": full_prompt},
                    *messages[-2:],
                ]):
                    content = chunk.content or ""
                    chunks.append(content)
                    if queue is not None and content:
                        await queue.put(("token", content))

            try:
                await asyncio.wait_for(_simple_stream(), timeout=AGENT_TIMEOUT_SECONDS)
            except asyncio.TimeoutError:
                from app.logger import log
                log.warning("agent timeout  name=%s  timeout=%ss", name, AGENT_TIMEOUT_SECONDS)
                chunks.append(f"\n\n[系统：{name} 执行超时，请重试或简化问题]")
            except Exception as e:
                if trace:
                    trace.error(name, str(e))
                raise

            output = _strip_markdown("".join(chunks))

            # 拼接引用卡片到 structured_data
            result_data = {"agent_output": output}
            if citations:
                result_data["structured_data"] = [{"type": "citation", **c} for c in citations]

            if trace:
                trace.agent_output(name, output)
                trace.agent_done(name)
            if queue is not None:
                await queue.put(("agent_done", name))
            return result_data

        return executor

    raise ValueError(f"unknown agent type: {config['type']}")
