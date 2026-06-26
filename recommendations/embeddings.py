"""Embeddings for RAG — OpenRouter (3072) or local sentence-transformers (384)."""

import logging

import httpx
from django.conf import settings

logger = logging.getLogger("hope_youth")

_local_model = None


def embedding_dimensions() -> int:
    return int(getattr(settings, "EMBEDDING_DIMENSIONS", 3072))


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    provider = getattr(settings, "EMBEDDING_PROVIDER", "openrouter").lower()
    if provider == "local":
        return _local_embed(texts)
    return _openrouter_embed(texts)


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]


def _local_embed(texts: list[str]) -> list[list[float]]:
    global _local_model
    if _local_model is None:
        from sentence_transformers import SentenceTransformer

        _local_model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
    vectors = _local_model.encode(
        texts, normalize_embeddings=True, show_progress_bar=False
    )
    return [vector.tolist() for vector in vectors]


def _openrouter_embed(texts: list[str]) -> list[list[float]]:
    if not settings.OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is required for cloud embeddings (3072 dimensions)."
        )

    model = getattr(settings, "EMBEDDING_MODEL", "openai/text-embedding-3-large")
    dimensions = embedding_dimensions()

    payload: dict = {
        "model": model,
        "input": texts,
        "dimensions": dimensions,
    }
    headers = {
        "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://hope-bridge.local",
        "X-Title": settings.PLATFORM_NAME,
    }

    try:
        with httpx.Client(timeout=120) as client:
            response = client.post(
                f"{settings.OPENROUTER_BASE_URL}/embeddings",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        logger.warning("Embedding API failure", extra={"error": str(exc)})
        raise RuntimeError(f"Embedding API failed: {exc}") from exc

    items = sorted(data["data"], key=lambda item: item["index"])
    vectors = [item["embedding"] for item in items]

    for vector in vectors:
        if len(vector) != dimensions:
            raise RuntimeError(
                f"Embedding dimension mismatch: expected {dimensions}, got {len(vector)}."
            )
    return vectors
