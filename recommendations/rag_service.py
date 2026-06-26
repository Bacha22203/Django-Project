"""Retrieval orchestration — hybrid-ready semantic search via Qdrant."""

from recommendations import embeddings, qdrant_service


# Build a search query from case risk level and summary
def build_retrieval_query(*, risk_level: str, governorate: str, summary: str) -> str:
    return (
        f"Youth student intervention guidance for {governorate} region. "
        f"Concern level: {risk_level}. Context: {summary[:400]}"
    )


# Turn query text into a vector and search Qdrant
def retrieve_relevant_chunks(query: str, *, limit: int | None = None) -> list[dict]:
    from django.conf import settings

    top_k = limit or settings.RAG_TOP_K
    vector = embeddings.embed_query(query)
    return qdrant_service.search_chunks(query_vector=vector, limit=top_k)


# Format retrieved chunks as text for the LLM prompt
def format_chunks_for_prompt(chunks: list[dict]) -> str:
    if not chunks:
        return "No retrieved sources."
    blocks: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        blocks.append(
            f"[Source {index}] Document: {chunk.get('document_name')} | "
            f"File: {chunk.get('source_file')} | Page: {chunk.get('page')}\n"
            f"{chunk.get('text', '')}"
        )
    return "\n\n".join(blocks)
