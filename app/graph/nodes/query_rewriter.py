"""query_rewriter — 独立查询改写节点

在意图识别之前执行，专门负责：
1. 上下文补全（"怎么申请" → "怎么申请退货"）
2. 问题拆分（"退货再买个新的" → ["退货", "推荐商品"]）
3. 实体提取（订单号、商品名、金额等）

轻量 LLM 调用，3s 超时。超时/失败则使用原 query 继续。
"""

import asyncio
import json
import re
from app.graph.state import AgentState
from app.llm import llm
from app.trace import get_trace
from app.logger import log


def _build_history(messages: list) -> str:
    """取最近 2 轮对话供指代消解"""
    lines = []
    for m in messages[-4:-1]:
        role = "用户" if m.type == "human" else "助手"
        lines.append(f"{role}: {str(m.content)[:200]}")
    return "\n".join(lines)


PROMPT = """你是一个电商助手的查询改写助手。你的任务是根据对话历史，将用户最新的输入改写得更完整。

## 任务

1. 上下文补全：如果用户说"怎么申请""那个东西"等指代不清的说法，参考历史补充完整
2. 问题拆分：如果用户一个输入包含多个意图，拆分成独立的子问题
3. 实体提取：提取订单号、商品名、金额等关键信息

## 输出格式

返回 JSON，不要加 markdown 标记：
{
  "rewritten_query": "改写后的完整查询（补全指代、修正错别字，保持原意）",
  "sub_queries": ["子问题1", "子问题2"],
  "entities": {"order_id": "", "product_name": "", "amount": ""}
}

如果不需要改写，rewritten_query 保持原样，sub_queries 只包含原 query。
如果实体不存在，对应字段留空。

## 历史对话

{history}

## 用户输入

{query}
"""


async def query_rewriter(state: AgentState) -> dict:
    trace = get_trace()
    query = state["messages"][-1].content if state.get("messages") else ""
    history = _build_history(state.get("messages", []))

    prompt = PROMPT.format(history=history, query=query)

    try:
        raw = await asyncio.wait_for(llm.ainvoke(prompt), timeout=3)
        raw = raw.content.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(raw)
    except (asyncio.TimeoutError, json.JSONDecodeError, Exception) as e:
        log.info("query_rewriter fallback  type=%s  query=%s", type(e).__name__, query)
        return {
            "rewritten_query": query,
            "sub_queries": [query],
            "sub_query_index": 0,
            "query_rewritten": False,
            "extracted_entities": {},
        }

    rewritten = result.get("rewritten_query", query) or query
    sub_queries = result.get("sub_queries", [query]) or [query]
    entities = result.get("entities", {})

    if trace:
        trace.llm_thinking("query_rewriter", f"改写：{query} → {rewritten}")

    return {
        "rewritten_query": rewritten,
        "sub_queries": sub_queries,
        "sub_query_index": 0,
        "query_rewritten": rewritten != query,
        "extracted_entities": entities,
    }
