"""tools — Agent 可用的工具函数

每个工具是 LangChain @tool 装饰的纯函数，供 create_react_agent 调用。
"""

from langchain_core.tools import tool

from app.logger import log
from app.memory.rag import get_rag


@tool
def knowledge_search(query: str) -> str:
    """检索知识库（FAQ / 政策 / 商品知识），返回相关文档片段。

    Args:
        query: 用户问题的关键词或句子
    """
    try:
        return get_rag().search_with_context(query=query, top_k=3)
    except Exception as e:
        log.warning("knowledge_search unavailable  reason=%s", str(e)[:60])
        return "【知识库暂不可用】"
