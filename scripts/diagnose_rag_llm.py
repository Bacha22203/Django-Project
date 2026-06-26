"""One-off diagnostic: Qdrant retrieval + OpenRouter LLM."""
import os
import sys
from pathlib import Path

# Point to project root and load Django
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "hope_youth_tn.settings")
django.setup()

import httpx
from django.conf import settings

from recommendations import qdrant_service
from recommendations.llm_service import LLMServiceError, generate_recommendation
from recommendations.rag_service import retrieve_relevant_chunks


def main():
    # Check Qdrant collection and try a sample search
    print("=== QDRANT ===")
    client = qdrant_service.get_qdrant_client()
    name = settings.QDRANT_COLLECTION
    info = client.get_collection(name)
    print("Collection:", name)
    print("Points:", info.points_count)
    print("Vector size:", qdrant_service._collection_vector_size(client, name))

    chunks = retrieve_relevant_chunks(
        "high risk student attendance declining intervention", limit=5
    )
    print("Retrieved chunks:", len(chunks))
    for c in chunks[:5]:
        print(
            " -",
            c.get("document_name"),
            "p.",
            c.get("page"),
            "score",
            round(c.get("score", 0), 3),
        )

    # Simple JSON test against OpenRouter
    print("\n=== LLM (OpenRouter simple JSON test) ===")
    print("Model:", settings.OPENROUTER_MODEL)
    payload = {
        "model": settings.OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": 'Return JSON only: {"ok": true}'},
            {"role": "user", "content": "Say ok in JSON"},
        ],
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=120) as http:
        r = http.post(
            f"{settings.OPENROUTER_BASE_URL}/chat/completions",
            headers=headers,
            json=payload,
        )
        print("Status:", r.status_code)
        if r.status_code != 200:
            print("Body:", r.text[:1200])
        else:
            data = r.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            print("Response preview:", content[:300])

    # Full recommendation flow with sample student context
    print("\n=== LLM (full recommendation flow) ===")
    ctx = (
        "Case code: TEST-001\nConcern level: High\nRisk score: 80/100\n"
        "Attendance: 62.3%\nGrade trend: Declining\nMissed days last term: 29"
    )
    try:
        result = generate_recommendation(student_context=ctx, retrieved_chunks=chunks)
        print("SUCCESS - actions:", len(result.recommended_actions))
        print("Justification preview:", result.justification[:200])
    except LLMServiceError as exc:
        print("FAILED:", type(exc).__name__, str(exc)[:800])
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
