"""Thin wrapper around LLM providers. Add a new provider = add one function + one line in generate_json."""
import time

import httpx

from ..config import settings


class LLMError(Exception):
    """Any failure talking to the AI provider."""


def is_configured() -> bool:
    if settings.llm_provider == "gemini":
        return bool(settings.gemini_api_key)
    if settings.llm_provider == "anthropic":
        return bool(settings.anthropic_api_key)
    return False


def _post_with_retry(url: str, headers: dict, payload: dict, attempts: int | None = None) -> dict:
    """Retry on rate-limit (429) and temporary overload (5xx) with exponential backoff."""
    attempts = attempts or settings.llm_max_attempts
    last = "unknown error"
    for attempt in range(attempts):
        try:
            res = httpx.post(url, headers=headers, json=payload, timeout=settings.llm_timeout_seconds)
        except httpx.HTTPError as exc:
            last = f"network error: {type(exc).__name__}"
        else:
            if res.status_code == 200:
                return res.json()
            last = f"HTTP {res.status_code}"
            if res.status_code not in (429, 500, 502, 503, 504):
                break  # e.g. 400/401/403/404: retrying will not help
        if attempt < attempts - 1:
            time.sleep(2**attempt)
    raise LLMError(f"AI provider request failed ({last})")


def _gemini(system: str, user: str, json_mode: bool) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    headers = {"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"}
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        # Thinking tokens may count toward this limit, so keep it generous
        "generationConfig": {"maxOutputTokens": 4096},
    }
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    if settings.gemini_thinking_level:
        payload["generationConfig"]["thinkingConfig"] = {"thinkingLevel": settings.gemini_thinking_level}
    try:
        data = _post_with_retry(url, headers, payload)
    except LLMError as exc:
        # Older models reject thinkingLevel with HTTP 400: retry once without it
        if "HTTP 400" in str(exc) and "thinkingConfig" in payload["generationConfig"]:
            del payload["generationConfig"]["thinkingConfig"]
            data = _post_with_retry(url, headers, payload)
        else:
            raise
    try:
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)
    except (KeyError, IndexError, TypeError):
        raise LLMError("Unexpected response format from Gemini")


def _anthropic(system: str, user: str) -> str:
    headers = {
        "x-api-key": settings.anthropic_api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": settings.anthropic_model,
        "max_tokens": 1500,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    data = _post_with_retry("https://api.anthropic.com/v1/messages", headers, payload)
    try:
        return "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
    except (KeyError, TypeError):
        raise LLMError("Unexpected response format from Claude API")


def generate_json(system: str, user: str) -> str:
    """Returns the model's raw text (expected to be JSON)."""
    return _generate(system, user, json_mode=True)


def generate_text(system: str, user: str) -> str:
    """Returns the model's plain-text answer (used by the interview coach)."""
    return _generate(system, user, json_mode=False)


def _generate(system: str, user: str, json_mode: bool) -> str:
    if settings.llm_provider == "gemini":
        return _gemini(system, user, json_mode)
    if settings.llm_provider == "anthropic":
        return _anthropic(system, user)
    raise LLMError("No LLM provider configured")
