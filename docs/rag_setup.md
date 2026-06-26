# Track F — RAG + LLM setup

## 1. Environment variables (`.env`)

### Qdrant Cloud (recommended — no Docker)

```env
QDRANT_URL=https://your-cluster-id.region.aws.cloud.qdrant.io
QDRANT_API_KEY=your-qdrant-api-key
QDRANT_COLLECTION=hope_bridge_kb
```

Leave `QDRANT_PATH` **empty** when using cloud.

### Local embedded Qdrant (optional fallback)

```env
QDRANT_PATH=qdrant_data
```

Do not set `QDRANT_URL` if using local path.

### OpenRouter (LLM + embeddings)

```env
OPENROUTER_API_KEY=your-key-here
OPENROUTER_MODEL=meta-llama/llama-3.3-70b-instruct:free

# Must match your Qdrant collection vector size (e.g. 3072)
EMBEDDING_PROVIDER=openrouter
EMBEDDING_MODEL=openai/text-embedding-3-large
EMBEDDING_DIMENSIONS=3072
```

## 2. Install dependencies

```powershell
pip install -r requirements.txt
```

## 3. Verify Qdrant connection

```powershell
python manage.py check_qdrant
```

## 4. Index knowledge-base PDFs into Qdrant Cloud

Place protocol PDFs `01_` … `08_` in `FilesForRAG-Recommendations/`, then:

```powershell
python manage.py migrate
python manage.py index_rag_documents --recreate
python manage.py check_qdrant
```

## 5. Counselor workflow

1. Open a **moderate** or **high** concern case.
2. Click **Generate AI recommendation**.
3. Review draft, citations, and PDF links.
4. **Approve** (creates support plans) or **Reject**.

If OpenRouter fails, the system uses a **rule-based fallback** automatically.

## 6. Safety

- LLM never changes case status or risk score.
- Drafts require counselor approval.
- Citations must reference indexed documents only.
