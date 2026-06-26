"""Index knowledge-base PDFs into Qdrant."""

from recommendations import embeddings, qdrant_service
from recommendations.document_loader import load_all_chunks


def index_knowledge_base(*, recreate: bool = False) -> int:
    # Load and split all PDFs into text chunks
    chunks = load_all_chunks()
    if not chunks:
        return 0

    # Turn chunk text into embedding vectors
    texts = [chunk.text for chunk in chunks]
    vectors = embeddings.embed_texts(texts)
    expected = embeddings.embedding_dimensions()
    if vectors and len(vectors[0]) != expected:
        raise RuntimeError(
            f"Embedding size {len(vectors[0])} does not match EMBEDDING_DIMENSIONS={expected}"
        )

    # Create or reset the Qdrant collection
    if recreate:
        qdrant_service.recreate_collection(len(vectors[0]))
    else:
        qdrant_service.ensure_collection(len(vectors[0]))

    # Store vectors with document metadata in Qdrant
    ids = [qdrant_service.make_point_id() for _ in chunks]
    payloads = [
        {
            "document_name": chunk.document_name,
            "source_file": chunk.source_file,
            "page": chunk.page,
            "text": chunk.text,
        }
        for chunk in chunks
    ]
    qdrant_service.upsert_chunks(ids=ids, vectors=vectors, payloads=payloads)
    return len(chunks)
