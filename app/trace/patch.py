"""patch — 工具调用和 LLM 调用的 hook 补丁

动态包装 tool 函数和 LLM，使每次调用自动走 trace 日志。
"""

import time
import functools
from typing import Any, Callable

from langchain_core.tools import BaseTool
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessageChunk, BaseMessage

from app.trace import get_trace


def _extract_tool_name(tool: BaseTool) -> str:
    return tool.name or tool.__class__.__name__


def _safe_val(v: Any, max_len: int = 200) -> Any:
    """将任意值转为 JSON 安全的表示"""
    if isinstance(v, (str, int, float, bool, type(None))):
        if isinstance(v, str) and len(v) > max_len:
            return v[:max_len] + "..."
        return v
    if isinstance(v, (list, tuple)):
        return [_safe_val(x, max_len) for x in v[:10]]  # 最多取前 10 个
    if isinstance(v, dict):
        return {k: _safe_val(vv, max_len) for k, vv in list(v.items())[:10]}
    # 不可序列化对象 → 转字符串
    try:
        s = str(v)
        return s[:max_len] + "..." if len(s) > max_len else s
    except Exception:
        return f"<{type(v).__name__}>"


def _extract_params(args: tuple, kwargs: dict) -> dict:
    """将工具调用的位置参数和关键字参数合并为 dict（安全序列化）"""
    params = {}
    if args:
        params["_args"] = [_safe_val(a, 100) for a in args]
    for k, v in kwargs.items():
        params[k] = _safe_val(v)
    return params


def _safe_trace(trace, method: str, *args):
    """安全调用 trace 方法，异常不扩散"""
    if trace is None:
        return
    try:
        getattr(trace, method)(*args)
    except Exception:
        pass  # trace 日志不应拖垮业务


def patch_tool(tool: BaseTool, agent_name: str) -> BaseTool:
    """给工具函数包装一层 trace 日志（幂等：已包装的不再重复包装）"""
    if getattr(tool, '_trace_patched', False):
        return tool
    original_func = tool.func if hasattr(tool, "func") and tool.func else tool._run

    @functools.wraps(original_func)
    def traced_run(*args, **kwargs):
        trace = get_trace()
        tool_name = _extract_tool_name(tool)
        params = _extract_params(args, kwargs)

        _safe_trace(trace, 'tool_call', agent_name, tool_name, params)

        t0 = time.time()
        try:
            result = original_func(*args, **kwargs)
            elapsed = (time.time() - t0) * 1000
            _safe_trace(trace, 'tool_result', agent_name, tool_name, str(result)[:500], elapsed)
            return result
        except Exception as e:
            elapsed = (time.time() - t0) * 1000
            _safe_trace(trace, 'error', agent_name, f"tool {tool_name} error: {e}")
            raise

    # 替换工具的 _run 方法
    if hasattr(tool, "func"):
        tool.func = traced_run
    tool._run = traced_run
    # 对 async 也做类似处理
    original_async = tool._arun if hasattr(tool, "_arun") else None
    if original_async:

        @functools.wraps(original_async)
        async def traced_arun(*args, **kwargs):
            trace = get_trace()
            tool_name = _extract_tool_name(tool)
            params = _extract_params(args, kwargs)
            _safe_trace(trace, 'tool_call', agent_name, tool_name, params)
            t0 = time.time()
            try:
                result = await original_async(*args, **kwargs)
                elapsed = (time.time() - t0) * 1000
                _safe_trace(trace, 'tool_result', agent_name, tool_name, str(result)[:500], elapsed)
                return result
            except Exception as e:
                _safe_trace(trace, 'error', agent_name, f"tool {tool_name} error: {e}")
                raise

        tool._arun = traced_arun

    tool._trace_patched = True
    return tool


def patch_all_agent_tools(tools: list[BaseTool], agent_name: str) -> list[BaseTool]:
    """批量包装一个 Agent 的所有工具"""
    return [patch_tool(t, agent_name) for t in tools]
