"""Unit tests for the RAG building blocks (no database, no network)."""
import pytest

from app.services import chunker, retrieval

NOTES = (
    "Normalization is the process of organizing a database to reduce redundancy. "
    "First normal form requires atomic values. Second normal form removes partial dependencies. "
) * 30


# ---------- chunker ----------
def test_chunker_respects_size_limit():
    chunks = chunker.chunk_text(NOTES, size=400, overlap=80)
    assert len(chunks) > 3
    assert all(len(c) <= 400 + 80 for c in chunks)


def test_chunker_keeps_all_words():
    text = "alpha beta gamma. " * 5 + "\n\n" + "delta epsilon zeta. " * 40
    joined = " ".join(chunker.chunk_text(text, size=200, overlap=40))
    for word in ["alpha", "gamma", "delta", "zeta"]:
        assert word in joined


def test_chunker_overlap_repeats_text_between_neighbours():
    chunks = chunker.chunk_text(NOTES, size=300, overlap=100)
    tail_words = chunks[0].split()[-4:]
    assert " ".join(tail_words) in chunks[1]


def test_chunker_empty_and_invalid():
    assert chunker.chunk_text("   \n\n  ") == []
    with pytest.raises(ValueError):
        chunker.chunk_text("hello", size=100, overlap=100)


def test_chunker_handles_one_giant_word_blob():
    chunks = chunker.chunk_text("x" * 5000, size=500, overlap=50)
    assert len(chunks) >= 10


# ---------- search maths ----------
def test_tokenize_drops_stopwords():
    assert retrieval.tokenize("What is the normalization of a DBMS?") == ["normalization", "dbms"]


def test_bm25_ranks_relevant_text_first():
    docs = [
        "Photosynthesis happens in plant leaves.",
        "A binary search tree keeps keys ordered for fast lookup.",
        "Deadlock occurs when processes wait for each other.",
    ]
    scores = retrieval.bm25_rank("explain binary search tree", docs)
    assert scores.index(max(scores)) == 1


def test_bm25_no_overlap_gives_zero():
    assert retrieval.bm25_rank("kubernetes", ["python lists and tuples"]) == [0.0]


def test_cosine_similarity():
    assert retrieval.cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert retrieval.cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert retrieval.cosine([0, 0], [1, 1]) == 0.0
