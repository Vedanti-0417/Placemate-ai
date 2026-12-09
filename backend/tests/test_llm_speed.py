"""Speed/robustness settings of the Gemini wrapper (no real network: httpx.post is faked)."""
import pytest

from app.config import settings
from app.services import llm


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body or {}

    def json(self):
        return self._body


OK_BODY = {"candidates": [{"content": {"parts": [{"text": "hello"}]}}]}


@pytest.fixture(autouse=True)
def gemini_enabled(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)  # no real waiting in tests


def test_low_thinking_level_is_sent_by_default(monkeypatch):
    sent = []
    monkeypatch.setattr(llm.httpx, "post", lambda url, **kw: sent.append(kw["json"]) or FakeResponse(200, OK_BODY))
    assert llm.generate_text("sys", "user") == "hello"
    assert sent[0]["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "low"}


def test_thinking_level_can_be_disabled(monkeypatch):
    monkeypatch.setattr(settings, "gemini_thinking_level", "")
    sent = []
    monkeypatch.setattr(llm.httpx, "post", lambda url, **kw: sent.append(kw["json"]) or FakeResponse(200, OK_BODY))
    llm.generate_text("sys", "user")
    assert "thinkingConfig" not in sent[0]["generationConfig"]


def test_model_rejecting_thinking_level_is_retried_without_it(monkeypatch):
    sent = []

    def fake_post(url, **kw):
        sent.append(kw["json"])
        return FakeResponse(400) if "thinkingConfig" in kw["json"]["generationConfig"] else FakeResponse(200, OK_BODY)

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    assert llm.generate_text("sys", "user") == "hello"
    assert len(sent) == 2 and "thinkingConfig" not in sent[1]["generationConfig"]


def test_worst_case_attempts_are_limited(monkeypatch):
    calls = []
    monkeypatch.setattr(llm.httpx, "post", lambda url, **kw: calls.append(1) or FakeResponse(503))
    with pytest.raises(llm.LLMError):
        llm.generate_text("sys", "user")
    assert len(calls) == settings.llm_max_attempts == 2


def test_auth_errors_are_not_retried(monkeypatch):
    calls = []
    monkeypatch.setattr(llm.httpx, "post", lambda url, **kw: calls.append(1) or FakeResponse(403))
    with pytest.raises(llm.LLMError):
        llm.generate_text("sys", "user")
    assert len(calls) == 1


def test_request_timeout_comes_from_settings(monkeypatch):
    seen = {}
    monkeypatch.setattr(llm.httpx, "post", lambda url, **kw: seen.update(kw) or FakeResponse(200, OK_BODY))
    llm.generate_text("sys", "user")
    assert seen["timeout"] == settings.llm_timeout_seconds == 30.0
