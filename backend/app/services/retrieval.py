"""Find the chunks most relevant to a question. Two strategies:
   1. Vector search (cosine similarity of embeddings) - understands meaning
   2. BM25 keyword search - works offline with no API key
Everything is scoped to ONE user's chunks, so one student can never see another's notes."""
import json
import math
import re
from collections import Counter
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models
from . import embeddings

STOPWORDS = set(
    "a an the and or but if of to in on at by for with about as is are was were be been being it its this that "
    "these those i you he she we they my your our their me what which who how why when where do does did can "
    "could should would will from into than then so not no yes tell explain please give".split()
) | set(
    # Hindi
    "है हैं का की के में से को और पर यह वह क्या कैसे एक तो भी कि जो था थे हो होता होती कर करते करना लिए साथ "
    # Marathi
    "आहे आणि काय म्हणजे चा ची चे च्या मध्ये ला ने हे ते ती या कसे का व "
    # Spanish / French / German (very common words)
    "de la que el en y los se del las un por con una su para es qué cómo le les des et est ce der die das und ist "
    # Arabic
    "في من على ما هو هي أن إلى عن مع هذا هذه ذلك "
    # Russian
    "и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по только ее мне было вот от меня "
    "такое это для из о об или при".split()
)


@dataclass
class Hit:
    chunk_id: int
    document_id: int
    title: str
    text: str
    score: float


# A word = a run of characters that are not spaces or punctuation. This works for every script:
# Latin, Devanagari (Hindi/Marathi), Tamil, Arabic, Cyrillic... The old pattern accepted only a-z,
# so questions in any other language produced ZERO search words.
# Kept on purpose: "." inside a word (node.js) and "+" "#" (c++, c#). Treated as separators: _ and -.
_SEPARATORS = (
    r"\s,;:!?()\[\]{}\"'<>/\\|=*^~`@$%&_\-"
    "\u2014\u2013\u201c\u201d\u2018\u2019"  # em/en dash, curly quotes
    "\u0964\u0965"  # Devanagari danda
    "\u060c\u061b\u061f"  # Arabic comma, semicolon, question mark
    "\u3001\u3002\uff0c\uff01\uff1f\uff1a\uff1b\uff08\uff09\u300c\u300d"  # CJK punctuation
    "\u00bf\u00a1"  # inverted ? and !
)
_WORD_RE = re.compile(f"[^{_SEPARATORS}]+")
# Chinese, Japanese, Thai and Korean are written without spaces between words, so a whole sentence would
# be ONE "word". Split those runs into overlapping character pairs (bigrams): a standard search trick.
_NO_SPACE_SCRIPT = "\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\u0e00-\u0e7f"
_SCRIPT_RUNS = re.compile(f"[{_NO_SPACE_SCRIPT}]+|[^{_NO_SPACE_SCRIPT}]+")
_NO_SPACE_CHAR = re.compile(f"[{_NO_SPACE_SCRIPT}]")


def _split_no_space_scripts(word: str) -> list[str]:
    if not _NO_SPACE_CHAR.search(word):
        return [word]
    out: list[str] = []
    for run in _SCRIPT_RUNS.findall(word):
        if _NO_SPACE_CHAR.match(run):
            out.extend([run] if len(run) == 1 else [run[i : i + 2] for i in range(len(run) - 1)])
        else:
            out.append(run)
    return out


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in _WORD_RE.findall(text.lower()):
        word = raw.strip(".")  # "database." and "database" must match
        for tok in _split_no_space_scripts(word):
            if not tok or tok in STOPWORDS:
                continue
            if len(tok) == 1 and tok.isascii():  # drop stray single letters like "a" or "s"
                continue
            tokens.append(tok)
    return tokens


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def bm25_rank(query: str, docs: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
    """BM25 score of the query against every doc (higher = better match)."""
    q_terms = set(tokenize(query))
    tokenized = [tokenize(d) for d in docs]
    n = len(tokenized)
    if not q_terms or n == 0:
        return [0.0] * n
    avg_len = sum(len(t) for t in tokenized) / n or 1.0
    df = Counter()
    for toks in tokenized:
        for term in q_terms & set(toks):
            df[term] += 1
    scores = []
    for toks in tokenized:
        tf = Counter(toks)
        score = 0.0
        for term in q_terms:
            if tf[term] == 0:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            score += idf * tf[term] * (k1 + 1) / (tf[term] + k1 * (1 - b + b * len(toks) / avg_len))
        scores.append(score)
    return scores


def retrieve(db: Session, user_id: int, query: str, k: int) -> tuple[list[Hit], str]:
    """Returns (top hits, method) where method is 'vector' or 'keyword'."""
    rows = db.execute(
        select(models.DocumentChunk, models.Document.title)
        .join(models.Document, models.Document.id == models.DocumentChunk.document_id)
        .where(models.DocumentChunk.user_id == user_id)  # <- the privacy boundary
    ).all()
    if not rows:
        return [], "keyword"

    # Vector search only if EVERY chunk has an embedding and the query can be embedded
    all_embedded = all(chunk.embedding for chunk, _ in rows)
    if all_embedded and embeddings.is_configured():
        try:
            q_vec = embeddings.embed_texts([query])[0]
            scored = [(cosine(q_vec, json.loads(c.embedding)), c, t) for c, t in rows]
            scored.sort(key=lambda x: x[0], reverse=True)
            return [Hit(c.id, c.document_id, t, c.text, round(s, 4)) for s, c, t in scored[:k]], "vector"
        except (embeddings.EmbeddingError, ValueError):
            pass  # fall through to keyword search

    scores = bm25_rank(query, [c.text for c, _ in rows])
    scored = [(s, c, t) for s, (c, t) in zip(scores, rows) if s > 0]
    scored.sort(key=lambda x: x[0], reverse=True)
    return [Hit(c.id, c.document_id, t, c.text, round(s, 4)) for s, c, t in scored[:k]], "keyword"


def top_terms(db: Session, user_id: int, n: int = 8) -> list[str]:
    """The most frequent topic words in the user's notes.
    Used to tell the student what they can ask about when a question matches nothing."""
    rows = db.scalars(
        select(models.DocumentChunk.text).where(models.DocumentChunk.user_id == user_id).limit(400)
    ).all()
    counts: Counter = Counter()
    for text in rows:
        # the tokenizer keeps dots (so "node.js" works), so trim them for display: "database." -> "database"
        words = (t.strip(".") for t in tokenize(text))
        counts.update(w for w in words if len(w) >= (5 if w.isascii() else 2) and not w.isdigit())
    # most frequent first; ties broken alphabetically so the answer is the same on every run
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [term for term, _ in ranked[:n]]


def has_chunks(db: Session, user_id: int) -> bool:
    return bool(db.scalar(select(func.count()).select_from(models.DocumentChunk).where(models.DocumentChunk.user_id == user_id)))
