"""Free web sources for questions the student's own notes do not cover.

Sources (no API key, no cost):
- Wikipedia: concept explanations, in the language of the question when that language has its own Wikipedia
- Stack Overflow: practical programming questions (only searched when the question looks like programming)

These pages are handed to the AI as numbered excerpts [W1], [W2]... and shown to the student as links.
Every network failure is swallowed: if the web is unreachable the coach still answers (and says so).
"""
import html
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from ..config import settings
from . import retrieval

log = logging.getLogger("placemate.web")

EXTRACT_CHARS = 900


@dataclass
class WebResult:
    title: str
    url: str
    snippet: str
    site: str  # e.g. "Wikipedia (en)" or "Stack Overflow"


# ---------------------------------------------------------------- the only place that touches the network
def _get_json(url: str, params: dict) -> dict:
    """One tiny function so tests can replace the network completely."""
    res = httpx.get(
        url,
        params=params,
        headers={"User-Agent": settings.web_user_agent, "Accept": "application/json"},
        timeout=settings.web_timeout_seconds,
        follow_redirects=True,
    )
    res.raise_for_status()
    return res.json()


# ---------------------------------------------------------------- language and query helpers
# (script range, Wikipedia language code)
_SCRIPTS = [
    (r"\u0900-\u097f", "hi"),  # Devanagari: Hindi (Marathi is checked separately)
    (r"\u0600-\u06ff", "ar"),
    (r"\u4e00-\u9fff", "zh"),
    (r"\u3040-\u30ff", "ja"),
    (r"\uac00-\ud7af", "ko"),
    (r"\u0400-\u04ff", "ru"),
    (r"\u0b80-\u0bff", "ta"),
    (r"\u0c00-\u0c7f", "te"),
    (r"\u0980-\u09ff", "bn"),
    (r"\u0a80-\u0aff", "gu"),
    (r"\u0c80-\u0cff", "kn"),
    (r"\u0d00-\u0d7f", "ml"),
    (r"\u0a00-\u0a7f", "pa"),
    (r"\u0e00-\u0e7f", "th"),
]
_MARATHI_HINTS = ("ळ", "आहे", "म्हणजे", "आणि", "नाही", "कसे", "काय")


def wiki_language(text: str) -> str | None:
    """Which Wikipedia language edition matches the script of this text? None = Latin script (use English)."""
    best, best_count = None, 0
    for pattern, code in _SCRIPTS:
        count = len(re.findall(f"[{pattern}]", text))
        if count > best_count:
            best, best_count = code, count
    if best == "hi" and any(h in text for h in _MARATHI_HINTS):
        return "mr"
    return best


def split_query(message: str) -> tuple[str, str]:
    """(english_query, native_query): topic words in Latin script vs in the student's own script."""
    tokens = [t for t in retrieval.tokenize(message) if not t.isdigit()]
    english = " ".join(t for t in tokens if t.isascii())[:120]
    native = " ".join(t for t in tokens if not t.isascii())[:120]
    if wiki_language(message) in ("zh", "ja", "ko", "th"):
        # these scripts have no spaces; tokenize() split them into character pairs for matching, which
        # would be a bad Wikipedia query. Use the sentence itself, minus punctuation.
        native = re.sub(r"[\W_]+", " ", message).strip()[:60]
    return english, native


_PROGRAMMING = re.compile(
    r"(`|\(\)|\berror\b|\bexception\b|\bbug\b|\bpython\b|\bjava\b|\bjavascript\b|\btypescript\b|\bsql\b|\breact\b|"
    r"\bnode\b|c\+\+|\bc#|\bcode\b|\bfunction\b|\barray\b|\bloop\b|\bapi\b|\bgit\b|\bdocker\b|\bregex\b|\bcompile|"
    r"\bsyntax\b|\bquery\b|\bdjango\b|\bflask\b|\bspring\b|\blinux\b|\bbash\b)",
    re.IGNORECASE,
)


def looks_like_programming(message: str) -> bool:
    return bool(_PROGRAMMING.search(message))


def _clean(text: str, limit: int = EXTRACT_CHARS) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", "", text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


# ---------------------------------------------------------------- the sources
def _wikipedia(lang: str, query: str, limit: int) -> list[WebResult]:
    data = _get_json(
        f"https://{lang}.wikipedia.org/w/api.php",
        {
            "action": "query", "generator": "search", "gsrsearch": query, "gsrlimit": limit,
            "prop": "extracts|info", "exintro": 1, "explaintext": 1, "exchars": EXTRACT_CHARS,
            "inprop": "url", "redirects": 1, "format": "json", "formatversion": 2,
        },
    )
    pages = sorted((data.get("query") or {}).get("pages") or [], key=lambda p: p.get("index", 99))
    out = []
    for page in pages:
        extract = _clean(page.get("extract", ""))
        title = page.get("title", "")
        if not extract or not title:
            continue
        url = page.get("fullurl") or f"https://{lang}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"
        out.append(WebResult(title, url, extract, f"Wikipedia ({lang})"))
    return out


def _stackoverflow(query: str, limit: int) -> list[WebResult]:
    data = _get_json(
        "https://api.stackexchange.com/2.3/search/excerpts",
        {"order": "desc", "sort": "relevance", "q": query, "site": "stackoverflow", "pagesize": limit},
    )
    out = []
    for item in data.get("items") or []:
        qid = item.get("question_id")
        title = _clean(item.get("title", ""), 160)
        excerpt = _clean(item.get("excerpt", ""))
        if qid and title and excerpt:
            out.append(WebResult(title, f"https://stackoverflow.com/questions/{qid}", excerpt, "Stack Overflow"))
    return out


def _safe(fn, *args) -> list[WebResult]:
    try:
        return fn(*args)
    except Exception as exc:  # network, timeout, bad JSON, rate limit: never break the answer
        log.warning("Web source failed (%s): %s: %s", fn.__name__, type(exc).__name__, exc)
        return []


def search(message: str) -> list[WebResult]:
    """Up to `web_max_results` pages relevant to the question. Returns [] if nothing was found or the web is down."""
    english, native = split_query(message)
    lang = wiki_language(message)
    n = max(2, settings.web_max_results)

    jobs = []
    if native and lang:
        jobs.append((_wikipedia, lang, native, n))  # the student's own language first
    if english:
        jobs.append((_wikipedia, "en", english, n))
        if looks_like_programming(message):
            jobs.append((_stackoverflow, english, n))
    if not jobs:
        return []

    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:  # all sources at the same time
        futures = [pool.submit(_safe, *job) for job in jobs]
        lists = [f.result() for f in futures]

    # Take the best result from each source in turn, so one source cannot crowd out the others
    merged: list[WebResult] = []
    seen: set[str] = set()
    for rank in range(n):
        for results in lists:
            if rank < len(results) and results[rank].url not in seen:
                seen.add(results[rank].url)
                merged.append(results[rank])
    return merged[: settings.web_max_results]
