"""Turn text into vectors (numbers) so we can search by meaning. Optional: falls back to keyword search."""
import httpx

from ..config import settings
from .llm import _post_with_retry

BATCH_SIZE = 50


class EmbeddingError(Exception):
    pass


def is_configured() -> bool:
    return settings.embedding_provider == "gemini" and bool(settings.gemini_api_key)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """One vector per input text, in the same order."""
    if not is_configured():
        raise EmbeddingError("Embeddings are not configured")
    from .llm import LLMError  # local import to keep module dependencies simple

    model = settings.gemini_embedding_model
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents"
    headers = {"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"}
    vectors: list[list[float]] = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        requests = []
        for t in batch:
            req = {"model": f"models/{model}", "content": {"parts": [{"text": t}]}}
            if settings.embedding_dimensions:
                req["outputDimensionality"] = settings.embedding_dimensions
            requests.append(req)
        try:
            data = _post_with_retry(url, headers, {"requests": requests})
            batch_vectors = [e["values"] for e in data["embeddings"]]
        except (LLMError, KeyError, TypeError, httpx.HTTPError) as exc:
            raise EmbeddingError(f"Embedding request failed: {exc}")
        if len(batch_vectors) != len(batch):
            raise EmbeddingError("Embedding service returned an unexpected number of vectors")
        vectors.extend(batch_vectors)
    return vectors
