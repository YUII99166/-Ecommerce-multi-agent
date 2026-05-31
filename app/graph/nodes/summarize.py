"""summarize_if_10 — 对话摘要生成

每满 10 轮调用 LLM 生成摘要，写入 ChromaDB。
Fast path 跳过摘要生成。
"""

_SUMMARIZE_PROMPT = """总结这段对话的关键信息：
1. 用户的核心需求是什么
2. 是否已解决
3. 需要记住的重要事实

对话内容：
{messages}"""

from app.graph.state import AgentState
from app.memory import save_summary as save_to_chroma
from app.llm import llm
from app.logger import log


async def summarize_if_10(state: AgentState) -> dict:
    # Fast path 跳过
    if state.get("path_level") == "fast":
        return {}

    round_count = state.get("round_count", 0)
    if round_count == 0 or round_count % 10 != 0:
        return {}

    messages = state.get("messages", [])
    text = "\n".join(f"{m.type}: {m.content[:200]}" for m in messages[-20:])

    summary = (await llm.ainvoke(_SUMMARIZE_PROMPT.format(messages=text))).content.strip()

    user_id = state.get("user_info", {}).get("user_id", "")
    if user_id and summary:
        start = max(0, round_count - 9)
        try:
            save_to_chroma(
                user_id=user_id,
                summary=summary,
                round_start=start,
                round_end=round_count,
            )
        except Exception as e:
            log.warning("summarize save fail  user_id=%s  reason=%s", user_id, str(e)[:60])

    return {}
