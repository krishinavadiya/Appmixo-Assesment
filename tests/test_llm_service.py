from types import SimpleNamespace
import pytest
from openai import APIConnectionError
from app.services import llm_service


def test_missing_api_key_raises(monkeypatch):
    monkeypatch.setattr(llm_service, "OPENAI_API_KEY", "replace_me")
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        llm_service.generate_answer("What is a Pod?", [])


def test_base_url_forwarded(monkeypatch):
    captured = {}

    class FakeCompletions:
        def create(self, **kwargs):
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="A Pod [Source 1]."))])

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr(llm_service, "OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(llm_service, "OPENAI_BASE_URL", "https://openrouter.ai/api/v1")
    monkeypatch.setattr(llm_service, "OPENAI_MODEL", "openrouter/free")
    monkeypatch.setattr(llm_service, "OpenAI", FakeClient)

    answer = llm_service.generate_answer(
        "What is a Pod?",
        [{"source_url": "https://example.com", "heading": "Pods", "text": "Pod info"}],
    )
    assert answer == "A Pod [Source 1]."
    assert captured == {"api_key": "test-key", "base_url": "https://openrouter.ai/api/v1"}


def test_openai_error_wrapped_as_runtime_error(monkeypatch):
    class FailingCompletions:
        def create(self, **kwargs):
            raise APIConnectionError(request=None)

    class FailingClient:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=FailingCompletions())

    monkeypatch.setattr(llm_service, "OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(llm_service, "OPENAI_BASE_URL", "")
    monkeypatch.setattr(llm_service, "OpenAI", FailingClient)

    with pytest.raises(RuntimeError, match="LLM request failed"):
        llm_service.generate_answer("What is a Pod?", [])
