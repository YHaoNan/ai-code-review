from __future__ import annotations

import sys
import types

from code_review_platform.modules.review_system.llm_factory import ReviewModelFactory


def _settings() -> dict[str, str]:
    return {
        "REVIEW_MODEL_BASE_URL": "https://example.invalid/v1",
        "REVIEW_MODEL_API_KEY": "test-key",
        "REVIEW_MODEL_NAME": "gpt-test",
    }


def test_create_chat_model_is_cached_globally(monkeypatch):
    created = {"count": 0}

    class _FakeChatOpenAI:
        def __init__(self, **kwargs):
            created["count"] += 1
            self.kwargs = kwargs

    fake_module = types.SimpleNamespace(ChatOpenAI=_FakeChatOpenAI)
    monkeypatch.setitem(sys.modules, "langchain_openai", fake_module)
    monkeypatch.setattr(ReviewModelFactory, "_cached_chat_model", None)
    monkeypatch.setattr(ReviewModelFactory, "_cached_model_config", None)

    first = ReviewModelFactory.create_chat_model(_settings())
    second = ReviewModelFactory.create_chat_model(_settings())

    assert first is second
    assert created["count"] == 1
