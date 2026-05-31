"""LLM 初始化

配置说明：
- 支持标准 OpenAI API 格式的任意模型
- 对于 DeepSeek 推理模型，自动处理 reasoning_content 字段
"""

from langchain_openai import ChatOpenAI
from app.config import get_settings

settings = get_settings()

llm = ChatOpenAI(
    model=settings.llm_model,
    api_key=settings.llm_api_key,
    base_url=settings.llm_base_url or None,
    temperature=settings.llm_temperature,
    timeout=30,
)


# ── Monkey-patch 1: 从流式响应中捕获 reasoning_content → 存入 additional_kwargs ──
import langchain_openai.chat_models.base as lc_base

_original_convert_delta = lc_base._convert_delta_to_message_chunk


def _patched_convert_delta(_dict, default_class):
    result = _original_convert_delta(_dict, default_class)
    if "reasoning_content" in _dict:
        rc = _dict["reasoning_content"]
        if hasattr(result, "additional_kwargs"):
            result.additional_kwargs["reasoning_content"] = rc
    return result


lc_base._convert_delta_to_message_chunk = _patched_convert_delta


# ── Monkey-patch 2: 从非流式响应中捕获 reasoning_content（query_rewriter 等用它）──
_original_convert_dict = lc_base._convert_dict_to_message


def _patched_convert_dict(_dict):
    result = _original_convert_dict(_dict)
    if "reasoning_content" in _dict:
        rc = _dict["reasoning_content"]
        if hasattr(result, "additional_kwargs"):
            result.additional_kwargs["reasoning_content"] = rc
    return result


lc_base._convert_dict_to_message = _patched_convert_dict


# ── Monkey-patch 3: 在发送请求时转发 reasoning_content → API ──
_original_convert = lc_base._convert_message_to_dict


def _patched_convert(message, api="chat/completions"):
    d = _original_convert(message, api)
    if hasattr(message, "additional_kwargs") and "reasoning_content" in message.additional_kwargs:
        d["reasoning_content"] = message.additional_kwargs["reasoning_content"]
    return d


lc_base._convert_message_to_dict = _patched_convert
