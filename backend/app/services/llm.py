"""Thin wrapper around LLM providers. Add a new provider = add one function + one line in generate_json."""
import json
import time
from collections.abc import Iterator

import httpx

from ..config import settings


class LLMError(Exception):
    """Any failure talking to the AI provider."""


class GroundingUnavailable(LLMError):
    """Google Search grounding was refused (for example: not allowed on the free Gemini tier)."""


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
    url = f"{settings.gemini_base_url}/models/{settings.gemini_model}:generateContent"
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


# =====================================================================
# Streaming: the answer arrives piece by piece, so the student sees words after about a second
# instead of staring at a spinner until the whole answer is ready.
# =====================================================================
RETRYABLE = (429, 500, 502, 503, 504)


def _stream_post(url: str, headers: dict, payload: dict) -> Iterator[dict]:
    """POST and yield each JSON object from the server-sent `data:` lines.
    Retries on 429/5xx ONLY before the first piece arrives (after that, retrying would repeat text)."""
    attempts = settings.llm_max_attempts
    timeout = httpx.Timeout(settings.llm_timeout_seconds, read=settings.llm_stream_idle_seconds)
    for attempt in range(attempts):
        started = False
        try:
            with httpx.stream("POST", url, headers=headers, json=payload, timeout=timeout) as res:
                if res.status_code != 200:
                    res.read()
                    if res.status_code in RETRYABLE and attempt < attempts - 1:
                        time.sleep(2**attempt)
                        continue
                    raise LLMError(f"AI provider request failed (HTTP {res.status_code})")
                for line in res.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data or data == "[DONE]":
                        continue
                    try:
                        obj = json.loads(data)
                    except ValueError:
                        continue
                    started = True
                    yield obj
                return
        except httpx.HTTPError as exc:
            if started:
                raise LLMError("The AI connection was interrupted") from exc
            if attempt < attempts - 1:
                time.sleep(2**attempt)
                continue
            raise LLMError(f"AI provider request failed (network error: {type(exc).__name__})") from exc


def _gemini_stream(system: str, user: str, google_search: bool) -> Iterator[dict]:
    url = f"{settings.gemini_base_url}/models/{settings.gemini_model}:streamGenerateContent?alt=sse"
    headers = {"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"}
    payload: dict = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"maxOutputTokens": 4096},
    }
    if settings.gemini_thinking_level:
        payload["generationConfig"]["thinkingConfig"] = {"thinkingLevel": settings.gemini_thinking_level}
    if google_search:
        payload["tools"] = [{"google_search": {}}]

    def run() -> Iterator[dict]:
        grounding = None
        for chunk in _stream_post(url, headers, payload):
            candidate = (chunk.get("candidates") or [{}])[0]
            for part in (candidate.get("content") or {}).get("parts") or []:
                if part.get("text") and not part.get("thought"):
                    yield {"type": "text", "text": part["text"]}
            meta = candidate.get("groundingMetadata")
            if meta:
                grounding = meta
        if grounding:
            yield {
                "type": "grounding",
                "web_sources": [
                    {"title": (c.get("web") or {}).get("title", ""), "url": (c.get("web") or {}).get("uri", "")}
                    for c in grounding.get("groundingChunks") or []
                    if (c.get("web") or {}).get("uri")
                ],
                "queries": grounding.get("webSearchQueries") or [],
                "suggestions_html": (grounding.get("searchEntryPoint") or {}).get("renderedContent"),
            }

    try:
        yield from run()
    except LLMError as exc:
        text = str(exc)
        if "HTTP 400" in text and "thinkingConfig" in payload["generationConfig"] and not google_search:
            # an older model rejected thinkingLevel: retry once without it
            del payload["generationConfig"]["thinkingConfig"]
            yield from run()
        elif google_search and any(f"HTTP {code}" in text for code in (400, 403, 404, 429)):
            raise GroundingUnavailable(text) from exc
        else:
            raise


def _anthropic_stream(system: str, user: str) -> Iterator[dict]:
    headers = {
        "x-api-key": settings.anthropic_api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": settings.anthropic_model,
        "max_tokens": 1500,
        "stream": True,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    for obj in _stream_post("https://api.anthropic.com/v1/messages", headers, payload):
        if obj.get("type") == "content_block_delta" and (obj.get("delta") or {}).get("type") == "text_delta":
            yield {"type": "text", "text": obj["delta"].get("text", "")}
        elif obj.get("type") == "error":
            raise LLMError("The AI service reported an error")


def stream_text(system: str, user: str, *, google_search: bool = False) -> Iterator[dict]:
    """Yields {"type": "text", "text": ...} pieces, then maybe one {"type": "grounding", ...} summary.
    google_search=True (Gemini only) lets the model use Google Search and report its sources."""
    if settings.llm_provider == "gemini":
        return _gemini_stream(system, user, google_search)
    if settings.llm_provider == "anthropic":
        return _anthropic_stream(system, user)
    raise LLMError("No LLM provider configured")
