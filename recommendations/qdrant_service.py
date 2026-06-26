"""Qdrant vector store for knowledge-base chunks."""

import uuid
from typing import Any

from django.conf import settings
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

_client: QdrantClient | None = None


def get_qdrant_client() -> QdrantClient:
    """Connect to Qdrant Cloud (URL + API key) or local embedded store (QDRANT_PATH)."""
    global _client
    if _client is not None:
        return _client

    cloud_url = getattr(settings, "QDRANT_URL", "") or ""
    api_key = getattr(settings, "QDRANT_API_KEY", "") or ""
    local_path = getattr(settings, "QDRANT_PATH", "") or ""

    if cloud_url:
        _client = QdrantClient(url=cloud_url, api_key=api_key or None)
    elif local_path:
        _client = QdrantClient(path=local_path)
    else:
        raise RuntimeError(
            "Qdrant is not configured. Set QDRANT_URL + QDRANT_API_KEY (cloud) "
            "or QDRANT_PATH (local) in your .env file."
        )
    return _client


def connection_info() -> dict:
    """Summary for health checks and management commands."""
    cloud_url = getattr(settings, "QDRANT_URL", "") or ""
    local_path = getattr(settings, "QDRANT_PATH", "") or ""
    return {
        "mode": "cloud" if cloud_url else "local",
        "url": cloud_url or None,
        "path": local_path or None,
        "collection": collection_name(),
    }


def collection_name() -> str:
    return settings.QDRANT_COLLECTION


def _collection_vector_size(client: QdrantClient, name: str) -> int | None:
    if not client.collection_exists(name):
        return None
    info = client.get_collection(name)
    vectors = info.config.params.vectors
    if isinstance(vectors, dict):
        first = next(iter(vectors.values()))
        return first.size
    return vectors.size


def ensure_collection(vector_size: int) -> None:
    client = get_qdrant_client()
    name = collection_name()
    if client.collection_exists(name):
        existing = _collection_vector_size(client, name)
        if existing and existing != vector_size:
            raise RuntimeError(
                f"Qdrant collection '{name}' expects {existing} dimensions, "
                f"but embeddings produce {vector_size}. "
                f"Align EMBEDDING_DIMENSIONS in .env or recreate the collection."
            )
        return
    client.create_collection(
        collection_name=name,
        vectors_config=qmodels.VectorParams(
            size=vector_size,
            distance=qmodels.Distance.COSINE,
        ),
    )


def recreate_collection(vector_size: int) -> None:
    client = get_qdrant_client()
    name = collection_name()
    if client.collection_exists(name):
        client.delete_collection(name)
    ensure_collection(vector_size)


def upsert_chunks(
    *,
    ids: list[str],
    vectors: list[list[float]],
    payloads: list[dict[str, Any]],
) -> None:
    if not ids:
        return
    ensure_collection(len(vectors[0]))
    client = get_qdrant_client()
    points = [
        qmodels.PointStruct(
            id=point_id,
            vector=vector,
            payload=payload,
        )
        for point_id, vector, payload in zip(ids, vectors, payloads, strict=True)
    ]
    client.upsert(collection_name=collection_name(), points=points)


def search_chunks(*, query_vector: list[float], limit: int = 5) -> list[dict[str, Any]]:
    client = get_qdrant_client()
    name = collection_name()
    if not client.collection_exists(name):
        return []

    response = client.query_points(
        collection_name=name,
        query=query_vector,
        limit=limit,
        with_payload=True,
    )
    results: list[dict[str, Any]] = []
    for hit in response.points:
        payload = dict(hit.payload or {})
        payload["score"] = hit.score
        results.append(payload)
    return results


def make_point_id() -> str:
    return str(uuid.uuid4())
