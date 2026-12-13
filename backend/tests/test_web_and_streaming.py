"""Web sources, source reporting, streaming. No real network or AI is ever used."""
import json

import httpx
import pytest

from app.config import settings
from app.services import coach, llm, websearch
from app.services.websearch import WebResult
from tests.test_rag_api import DBMS, OS, _chat, _enable_ai, _upload

ORIGINAL_GET_JSON = websearch._get_json  # the real function (the autouse fixture replaces it per test)

WIKI_PAGE = WebResult("Deadlock (computer science)", "https://en.wikipedia.org/wiki/Deadlock", "A deadlock is a state in which each member waits.", "Wikipedia (en)")
SO_PAGE = WebResult("What is a mutex?", "https://stackoverflow.com/questions/1", "A mutex is a lock.", "Stack Overflow")


def fake_web(monkeypatch, results):
    calls = []
    monkeypatch.setattr(websearch, "search", lambda message: calls.append(message) or list(results))
    return calls


def ai(monkeypatch, reply="Answer."):
    seen = {}

    def fake(system, user):
        seen["system"], seen["user"] = system, user
        return reply

    _enable_ai(monkeypatch, fake)
    return seen


# ======================= websearch: languages and queries =======================
@pytest.mark.parametrize("text,lang", [
    ("What is deadlock?", None), ("डेडलॉक क्या है?", "hi"), ("नॉर्मलायझेशन म्हणजे काय?", "mr"),
    ("ما هو الجمود؟", "ar"), ("什么是死锁？", "zh"), ("Что такое блокировка?", "ru"), ("டெட்லாக் என்றால் என்ன", "ta"),
])
def test_wikipedia_language_follows_the_script(text, lang):
    assert websearch.wiki_language(text) == lang


def test_hinglish_keeps_only_the_english_topic_words_for_english_wikipedia():
    english, native = websearch.split_query("deadlock kya hai samjhao")
    assert "deadlock" in english and native == ""


# ======================= websearch: parsing =======================
def test_wikipedia_results_are_parsed_ordered_and_cleaned(monkeypatch):
    payload = {"query": {"pages": [
        {"title": "B page", "index": 2, "fullurl": "https://en.wikipedia.org/wiki/B", "extract": "Second   result <b>text</b>."},
        {"title": "A page", "index": 1, "fullurl": "https://en.wikipedia.org/wiki/A", "extract": "First &amp; best."},
        {"title": "Empty", "index": 3, "fullurl": "https://en.wikipedia.org/wiki/E", "extract": ""},
    ]}}
    monkeypatch.setattr(websearch, "_get_json", lambda url, params: payload)
    out = websearch._wikipedia("en", "anything", 3)
    assert [r.title for r in out] == ["A page", "B page"]  # ordered, empty extract dropped
    assert out[0].snippet == "First & best." and out[1].snippet == "Second result text."
    assert out[0].site == "Wikipedia (en)"


def test_wikipedia_url_is_built_when_the_api_omits_it(monkeypatch):
    payload = {"query": {"pages": [{"title": "Database normalization", "index": 1, "extract": "text"}]}}
    monkeypatch.setattr(websearch, "_get_json", lambda url, params: payload)
    assert websearch._wikipedia("hi", "q", 1)[0].url == "https://hi.wikipedia.org/wiki/Database_normalization"


def test_stackoverflow_results_are_parsed_and_tags_stripped(monkeypatch):
    payload = {"items": [
        {"question_id": 42, "title": "How to &quot;join&quot; lists?", "excerpt": "Use <span class=\"highlight\">join</span>()."},
        {"question_id": None, "title": "no id", "excerpt": "x"},
    ]}
    monkeypatch.setattr(websearch, "_get_json", lambda url, params: payload)
    out = websearch._stackoverflow("join lists", 3)
    assert len(out) == 1
    assert out[0].url == "https://stackoverflow.com/questions/42"
    assert out[0].title == 'How to "join" lists?' and out[0].snippet == "Use join()."


def test_requests_identify_themselves_with_a_user_agent(monkeypatch):
    seen = {}

    class Resp:
        def raise_for_status(self): pass
        def json(self): return {}

    monkeypatch.setattr(websearch.httpx, "get", lambda url, **kw: seen.update(kw) or Resp())
    ORIGINAL_GET_JSON("https://en.wikipedia.org/w/api.php", {"q": 1})
    assert seen["headers"]["User-Agent"] == settings.web_user_agent
    assert seen["timeout"] == settings.web_timeout_seconds


# ======================= websearch: search() =======================
def test_search_combines_sources_fairly_and_removes_duplicates(monkeypatch):
    def fake(url, params):
        if "wikipedia" in url:
            return {"query": {"pages": [
                {"title": f"W{i}", "index": i, "fullurl": f"https://en.wikipedia.org/wiki/W{i}", "extract": "text"} for i in (1, 2, 3)
            ]}}
        return {"items": [{"question_id": i, "title": f"S{i}", "excerpt": "text"} for i in (1, 2, 3)]}

    monkeypatch.setattr(websearch, "_get_json", fake)
    monkeypatch.setattr(settings, "web_max_results", 4)
    out = websearch.search("python list error")  # programming question: both sources are used
    assert [r.title for r in out] == ["W1", "S1", "W2", "S2"]  # alternates, so neither source crowds out the other


def test_one_failing_source_does_not_break_the_others(monkeypatch):
    def fake(url, params):
        if "stackexchange" in url:
            raise httpx.ConnectError("boom")
        return {"query": {"pages": [{"title": "A", "index": 1, "fullurl": "https://en.wikipedia.org/wiki/A", "extract": "t"}]}}

    monkeypatch.setattr(websearch, "_get_json", fake)
    assert [r.title for r in websearch.search("python error handling")] == ["A"]


def test_everything_failing_gives_an_empty_list_not_an_exception():
    assert websearch.search("what is deadlock") == []  # the autouse fixture makes the network raise


def test_hindi_question_searches_hindi_wikipedia_only(monkeypatch):
    urls = []
    monkeypatch.setattr(websearch, "_get_json", lambda url, params: urls.append(url) or {})
    websearch.search("डेडलॉक क्या है")
    assert urls == ["https://hi.wikipedia.org/w/api.php"]


def test_stack_overflow_is_only_searched_for_programming_questions(monkeypatch):
    urls = []
    monkeypatch.setattr(websearch, "_get_json", lambda url, params: urls.append(url) or {})
    websearch.search("what is deadlock")
    assert all("stackexchange" not in u for u in urls)
    urls.clear()
    websearch.search("python exception handling")
    assert any("stackexchange" in u for u in urls)


# ======================= when does the coach use the web? =======================
def test_notes_that_cover_the_question_do_not_trigger_a_web_search(client, auth_headers, monkeypatch):
    calls = fake_web(monkeypatch, [WIKI_PAGE])
    seen = ai(monkeypatch, "Deadlock needs four conditions [1].")
    _upload(client, auth_headers, OS, "os.txt", "OS")
    body = _chat(client, auth_headers, "What are the Coffman conditions for deadlock?").json()
    assert calls == [] and body["web_sources"] == []
    assert "<web>" not in seen["user"]


def test_question_outside_the_notes_uses_the_web_and_reports_the_pages(client, auth_headers, monkeypatch):
    fake_web(monkeypatch, [WIKI_PAGE, SO_PAGE])
    seen = ai(monkeypatch, "According to Wikipedia, a deadlock is a standoff [W1].")
    _upload(client, auth_headers, DBMS, "dbms.txt", "DBMS")
    body = _chat(client, auth_headers, "Explain deadlock in operating systems").json()
    assert "<web>" in seen["user"] and "[W1] (Wikipedia (en): Deadlock" in seen["user"]
    assert "[W2]" in seen["user"]
    assert [w["url"] for w in body["web_sources"]] == ["https://en.wikipedia.org/wiki/Deadlock"]  # only the cited one
    assert body["web_sources"][0]["cited"] is True and body["web_sources"][0]["site"] == "Wikipedia (en)"
    assert body["sources"] == [] and body["grounded"] is False


def test_pages_that_were_consulted_but_not_cited_are_still_listed_honestly(client, auth_headers, monkeypatch):
    fake_web(monkeypatch, [WIKI_PAGE])
    ai(monkeypatch, "A deadlock is when processes wait forever.")  # no [W1] marker
    body = _chat(client, auth_headers, "Explain deadlock in operating systems").json()
    assert len(body["web_sources"]) == 1 and body["web_sources"][0]["cited"] is False


def test_web_can_be_switched_off_per_question(client, auth_headers, monkeypatch):
    calls = fake_web(monkeypatch, [WIKI_PAGE])
    seen = ai(monkeypatch)
    res = client.post("/api/chat", json={"message": "Explain deadlock in operating systems", "web": False}, headers=auth_headers)
    assert res.status_code == 200 and calls == [] and "<web>" not in seen["user"]


def test_web_provider_off_never_searches(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "web_search_provider", "off")
    calls = fake_web(monkeypatch, [WIKI_PAGE])
    ai(monkeypatch)
    _chat(client, auth_headers, "Explain deadlock in operating systems")
    assert calls == []


def test_greetings_and_followups_do_not_trigger_a_web_search(client, auth_headers, monkeypatch):
    calls = fake_web(monkeypatch, [WIKI_PAGE])
    ai(monkeypatch)
    _chat(client, auth_headers, "hello")
    _chat(client, auth_headers, "Explain deadlock in operating systems")  # real question: 1 search
    _chat(client, auth_headers, "explain more")  # follow-up: no search
    assert calls == ["Explain deadlock in operating systems"]


def test_no_web_results_is_explained_to_the_student(client, auth_headers, monkeypatch):
    fake_web(monkeypatch, [])
    ai(monkeypatch, "A deadlock is a standoff.")
    body = _chat(client, auth_headers, "Explain deadlock in operating systems").json()
    assert body["web_sources"] == [] and "general knowledge" in body["notice"]


def test_google_refused_and_no_pages_found_says_both(client, auth_headers, monkeypatch):
    google_ai(monkeypatch, refuse=True)
    fake_web(monkeypatch, [])
    notice = _chat(client, auth_headers, "Explain deadlock in operating systems").json()["notice"]
    assert "paid tier" in notice and "general knowledge" in notice


def test_system_prompt_explains_how_to_use_and_cite_web_sources(client, auth_headers, monkeypatch):
    seen = ai(monkeypatch)
    _chat(client, auth_headers, "Explain deadlock in operating systems")
    assert "[W1]" in seen["system"] and "Wikipedia" in seen["system"] and "Never invent citations" in seen["system"]


# ======================= no AI key: the web still helps =======================
def test_without_ai_the_web_excerpts_are_shown_with_their_sources(client, auth_headers, monkeypatch):
    fake_web(monkeypatch, [WIKI_PAGE])
    body = _chat(client, auth_headers, "Explain deadlock in operating systems").json()
    assert body["mode"] == "web" and "A deadlock is a state" in body["answer"]
    assert body["web_sources"][0]["url"] == WIKI_PAGE.url


def test_without_ai_and_without_web_results_it_says_nothing_was_found(client, auth_headers, monkeypatch):
    fake_web(monkeypatch, [])
    assert _chat(client, auth_headers, "Explain deadlock in operating systems").json()["mode"] == "no_context"


# ======================= Google Search grounding (optional, paid Gemini tier) =======================
def google_ai(monkeypatch, events=None, refuse=False):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")
    monkeypatch.setattr(settings, "web_search_provider", "google")
    calls = []

    def fake_stream(system, user, *, google_search=False):
        calls.append(google_search)
        if google_search and refuse:
            raise llm.GroundingUnavailable("AI provider request failed (HTTP 403)")
        for ev in events or [{"type": "text", "text": "Answer from Google."}]:
            yield ev

    monkeypatch.setattr(llm, "stream_text", fake_stream)
    return calls


def test_google_grounding_sources_queries_and_suggestions_are_reported_and_saved(client, auth_headers, monkeypatch):
    html = '<div class="chip"><a href="https://www.google.com/search?q=deadlock">deadlock</a></div>'
    calls = google_ai(monkeypatch, [
        {"type": "text", "text": "A deadlock is a standoff."},
        {"type": "grounding", "queries": ["what is deadlock"], "suggestions_html": html,
         "web_sources": [{"title": "geeksforgeeks.org", "url": "https://vertexaisearch.cloud.google.com/r/1"},
                         {"title": "geeksforgeeks.org", "url": "https://vertexaisearch.cloud.google.com/r/1"},
                         {"title": "wikipedia.org", "url": "https://vertexaisearch.cloud.google.com/r/2"}]},
    ])
    fake_web(monkeypatch, [WIKI_PAGE])  # must NOT be used when Google is available
    body = _chat(client, auth_headers, "Explain deadlock in operating systems").json()
    assert calls == [True]
    assert [w["title"] for w in body["web_sources"]] == ["geeksforgeeks.org", "wikipedia.org"]  # deduplicated
    assert body["web_queries"] == ["what is deadlock"] and body["search_suggestions"] == html
    saved = client.get("/api/chat/history", headers=auth_headers).json()[-1]
    assert saved["search_suggestions"] == html and len(saved["web_sources"]) == 2


def test_when_google_refuses_the_free_sources_are_used_instead(client, auth_headers, monkeypatch):
    calls = google_ai(monkeypatch, refuse=True)
    fake_web(monkeypatch, [WIKI_PAGE])
    body = _chat(client, auth_headers, "Explain deadlock in operating systems").json()
    assert calls == [True, False]  # tried Google, then asked again without it
    assert body["mode"] == "ai" and "paid tier" in body["notice"]
    assert body["web_sources"][0]["url"] == WIKI_PAGE.url


def test_google_is_not_used_when_the_notes_already_cover_the_question(client, auth_headers, monkeypatch):
    calls = google_ai(monkeypatch)
    _upload(client, auth_headers, OS, "os.txt", "OS")
    _chat(client, auth_headers, "What are the Coffman conditions for deadlock?")
    assert calls == [False]


# ======================= streaming endpoint =======================
def read_sse(client, headers, message, **extra):
    events = []
    with client.stream("POST", "/api/chat/stream", json={"message": message, **extra}, headers=headers) as res:
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("text/event-stream")
        assert res.headers["x-accel-buffering"] == "no" and res.headers["cache-control"] == "no-cache"
        name = None
        for line in res.iter_lines():
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                events.append((name, json.loads(line[5:].strip())))
    return events


def test_stream_requires_login(client):
    assert client.post("/api/chat/stream", json={"message": "hello there"}).status_code == 401


def test_stream_sends_pieces_then_a_final_event_with_everything(client, auth_headers, monkeypatch):
    ai(monkeypatch, "Normalization reduces redundancy [1]. It has several normal forms.")
    _upload(client, auth_headers)
    events = read_sse(client, auth_headers, "What is normalization?")
    names = [n for n, _ in events]
    assert names[-1] == "final" and names.count("final") == 1
    assert names.count("delta") >= 2  # arrived in several pieces
    pieces = "".join(d["text"] for n, d in events if n == "delta")
    final = events[-1][1]
    assert pieces.strip() == final["answer"] and final["mode"] == "ai" and final["sources"]


def test_stream_announces_the_web_search_before_the_answer(client, auth_headers, monkeypatch):
    fake_web(monkeypatch, [WIKI_PAGE])
    ai(monkeypatch, "A deadlock is a standoff [W1].")
    names = [n for n, _ in read_sse(client, auth_headers, "Explain deadlock in operating systems")]
    assert names[0] == "status" and names[-1] == "final"


def test_stream_saves_the_conversation(client, auth_headers, monkeypatch):
    fake_web(monkeypatch, [WIKI_PAGE])
    ai(monkeypatch, "A deadlock is a standoff [W1].")
    read_sse(client, auth_headers, "Explain deadlock in operating systems")
    history = client.get("/api/chat/history", headers=auth_headers).json()
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[1]["content"] == "A deadlock is a standoff [W1]."
    assert history[1]["web_sources"][0]["url"] == WIKI_PAGE.url and history[1]["mode"] == "ai"


def test_stream_keeps_non_english_text_intact(client, auth_headers, monkeypatch):
    reply = "## डेडलॉक\n\n**परिभाषा**: प्रोसेस इंतज़ार करते हैं। 你好 😊"
    ai(monkeypatch, reply)
    events = read_sse(client, auth_headers, "डेडलॉक क्या है?")
    assert "".join(d["text"] for n, d in events if n == "delta") == reply
    assert events[-1][1]["answer"] == reply


def test_stream_works_without_ai_by_sending_just_the_final_event(client, auth_headers):
    events = read_sse(client, auth_headers, "What is normalization?")
    assert [n for n, _ in events] == ["final"] and events[0][1]["mode"] == "no_context"


def test_stream_respects_the_daily_limit_before_streaming_starts(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "max_chat_messages_per_day", 1)
    ai(monkeypatch)
    read_sse(client, auth_headers, "What is normalization?")
    res = client.post("/api/chat/stream", json={"message": "one more question"}, headers=auth_headers)
    assert res.status_code == 429  # a normal error, not a broken stream


def test_a_crash_inside_the_stream_becomes_an_error_event(client, auth_headers, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("secret internals")
        yield  # pragma: no cover

    monkeypatch.setattr(coach, "answer_stream", boom)
    events = read_sse(client, auth_headers, "What is normalization?")
    assert events[-1][0] == "error" and "secret internals" not in json.dumps(events)


def test_ai_failure_midway_keeps_the_text_already_shown(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")

    def broken(system, user, *, google_search=False):
        yield {"type": "text", "text": "Normalization reduces "}
        raise llm.LLMError("The AI connection was interrupted")

    monkeypatch.setattr(llm, "stream_text", broken)
    final = read_sse(client, auth_headers, "What is normalization?")[-1][1]
    assert final["answer"] == "Normalization reduces" and "cut short" in final["notice"]


# ======================= low-level streaming client (fake HTTP) =======================
class FakeStream:
    def __init__(self, status=200, lines=(), fail_after=None):
        self.status_code, self.lines, self.fail_after = status, list(lines), fail_after

    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return b""

    def iter_lines(self):
        for i, line in enumerate(self.lines):
            if self.fail_after is not None and i >= self.fail_after:
                raise httpx.ReadError("connection dropped")
            yield line


def sse(obj):
    return "data: " + json.dumps(obj)


@pytest.fixture()
def gemini_on(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


def gem(text=None, **extra):
    cand = {"content": {"parts": [{"text": text}]}} if text is not None else {}
    cand.update(extra)
    return sse({"candidates": [cand]})


def test_gemini_stream_yields_text_pieces_and_skips_thinking_parts(gemini_on, monkeypatch):
    lines = [gem("Hel"), sse({"candidates": [{"content": {"parts": [{"text": "secret thoughts", "thought": True}]}}]}), gem("lo"), "", ": keep-alive"]
    monkeypatch.setattr(llm.httpx, "stream", lambda method, url, **kw: FakeStream(200, lines))
    out = list(llm.stream_text("sys", "user"))
    assert [e["text"] for e in out] == ["Hel", "lo"]


def test_gemini_stream_reports_grounding_sources(gemini_on, monkeypatch):
    meta = {"groundingMetadata": {
        "webSearchQueries": ["q1"],
        "groundingChunks": [{"web": {"uri": "https://example.com/a", "title": "example.com"}}, {"web": {}}],
        "searchEntryPoint": {"renderedContent": "<div>chip</div>"},
    }}
    monkeypatch.setattr(llm.httpx, "stream", lambda method, url, **kw: FakeStream(200, [gem("Hi"), gem(None, **meta)]))
    out = list(llm.stream_text("sys", "user", google_search=True))
    assert out[-1] == {"type": "grounding", "queries": ["q1"], "suggestions_html": "<div>chip</div>",
                       "web_sources": [{"title": "example.com", "url": "https://example.com/a"}]}


def test_google_tool_is_sent_only_when_requested(gemini_on, monkeypatch):
    sent = []
    monkeypatch.setattr(llm.httpx, "stream", lambda method, url, **kw: sent.append((url, kw["json"])) or FakeStream(200, [gem("x")]))
    list(llm.stream_text("s", "u"))
    list(llm.stream_text("s", "u", google_search=True))
    assert "tools" not in sent[0][1] and sent[1][1]["tools"] == [{"google_search": {}}]
    assert sent[0][0].endswith(":streamGenerateContent?alt=sse")
    assert sent[0][1]["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "low"}


@pytest.mark.parametrize("code", [400, 403, 404, 429])
def test_refused_google_search_raises_the_special_error(gemini_on, monkeypatch, code):
    monkeypatch.setattr(llm.httpx, "stream", lambda method, url, **kw: FakeStream(code))
    with pytest.raises(llm.GroundingUnavailable):
        list(llm.stream_text("s", "u", google_search=True))


def test_other_errors_without_google_are_plain_llm_errors(gemini_on, monkeypatch):
    monkeypatch.setattr(llm.httpx, "stream", lambda method, url, **kw: FakeStream(401))
    with pytest.raises(llm.LLMError) as exc:
        list(llm.stream_text("s", "u"))
    assert not isinstance(exc.value, llm.GroundingUnavailable)


def test_model_that_rejects_thinking_level_is_retried_without_it(gemini_on, monkeypatch):
    sent = []

    def fake(method, url, **kw):
        sent.append(kw["json"])
        return FakeStream(400) if "thinkingConfig" in kw["json"]["generationConfig"] else FakeStream(200, [gem("ok")])

    monkeypatch.setattr(llm.httpx, "stream", fake)
    assert [e["text"] for e in llm.stream_text("s", "u")] == ["ok"]
    assert len(sent) == 2 and "thinkingConfig" not in sent[1]["generationConfig"]


def test_busy_server_is_retried_before_the_first_piece(gemini_on, monkeypatch):
    responses = [FakeStream(503), FakeStream(200, [gem("fine")])]
    monkeypatch.setattr(llm.httpx, "stream", lambda method, url, **kw: responses.pop(0))
    assert [e["text"] for e in llm.stream_text("s", "u")] == ["fine"]


def test_connection_dropping_midway_is_reported_not_repeated(gemini_on, monkeypatch):
    calls = []
    monkeypatch.setattr(llm.httpx, "stream", lambda method, url, **kw: calls.append(1) or FakeStream(200, [gem("part"), gem("two")], fail_after=1))
    stream = llm.stream_text("s", "u")
    assert next(stream)["text"] == "part"
    with pytest.raises(llm.LLMError, match="interrupted"):
        next(stream)
    assert len(calls) == 1  # never restarted, so no repeated text


def test_claude_stream_yields_text_deltas(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "anthropic_api_key", "fake-key")
    lines = ["event: message_start", sse({"type": "message_start"}),
             sse({"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Hel"}}),
             sse({"type": "content_block_delta", "delta": {"type": "text_delta", "text": "lo"}}),
             sse({"type": "message_stop"})]
    seen = {}
    monkeypatch.setattr(llm.httpx, "stream", lambda method, url, **kw: seen.update(kw) or FakeStream(200, lines))
    assert [e["text"] for e in llm.stream_text("s", "u")] == ["Hel", "lo"]
    assert seen["json"]["stream"] is True


def test_claude_error_event_becomes_an_llm_error(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "anthropic_api_key", "fake-key")
    monkeypatch.setattr(llm.httpx, "stream", lambda method, url, **kw: FakeStream(200, [sse({"type": "error", "error": {"message": "x"}})]))
    with pytest.raises(llm.LLMError):
        list(llm.stream_text("s", "u"))
