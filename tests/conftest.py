"""pytest 配置 — 测试环境无需真实 LLM / 外部依赖"""

import pytest


@pytest.fixture(autouse=True)
def mock_llm_env(monkeypatch):
    """所有测试使用 fake LLM，不发起真实 API 调用"""
    monkeypatch.setenv("LLM_API_KEY", "sk-test")
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:9999")
