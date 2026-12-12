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
)


@dataclass
class Hit:
    chunk_id: int
    document_id: int
    title: str
    text: str
    score: float


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9+#.]+", text.lower()) if t not in STOPWORDS and len(t) > 1]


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
        counts.update(w for w in words if len(w) >= 5 and not w.isdigit())
    # most frequent first; ties broken alphabetically so the answer is the same on every run
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [term for term, _ in ranked[:n]]


def has_chunks(db: Session, user_id: int) -> bool:
    return bool(db.scalar(select(func.count()).select_from(models.DocumentChunk).where(models.DocumentChunk.user_id == user_id)))
