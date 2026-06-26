# RAG Architecture — Hope Bridge (Track F)

Deep technical reference for oral defense. Files are listed **in execution order**.

---

## Overview

Hope Bridge uses **Retrieval-Augmented Generation (RAG)** to help counselors draft support plans. The system:

1. **Indexes** school protocol PDFs into **Qdrant** (vector database)
2. **Retrieves** relevant chunks when a counselor opens a case
3. **Generates** a structured JSON draft via **OpenRouter** LLM
4. Requires **human approval** before any plan becomes an official intervention

PostgreSQL stores the draft (`recommendations_interventionrecommendation`). Qdrant stores embeddings only.

---

## Phase A — Offline indexing (run once)

### Step 1 — `FilesForRAG-Recommendations/`

**What:** Source PDFs named `01_...pdf` through `08_...pdf` (school protocols).

**Why:** Ground truth documents counselors trust. No web scraping — controlled knowledge base.

---

### Step 2 — `recommendations/document_loader.py`

| Function | Role |
|----------|------|
| `iter_indexable_pdfs()` | Finds PDFs matching `^0[1-8]_.*\.pdf$` |
| `load_all_chunks()` | Reads each page with **pypdf**, splits into ~450-word chunks with 80-word overlap |
| `human_document_name()` | Turns `03_Family_Intervention_Guidelines.pdf` → display name |
| `DocumentChunk` dataclass | Holds `document_name`, `source_file`, `page`, `text` |

**Output:** List of text chunks ready for embedding.

---

### Step 3 — `recommendations/embeddings.py`

| Function | Role |
|----------|------|
| `embed_texts()` | Batch-embeds chunk texts |
| `embed_query()` | Embeds a single search query at runtime |
| `_openrouter_embed()` | Calls OpenRouter `/embeddings` with `text-embedding-3-large` (3072 dims) |
| `_local_embed()` | Fallback: `sentence-transformers/all-MiniLM-L6-v2` (384 dims) if `EMBEDDING_PROVIDER=local` |

**Critical:** `EMBEDDING_DIMENSIONS` must match Qdrant collection size.

---

### Step 4 — `recommendations/qdrant_service.py`

| Function | Role |
|----------|------|
| `get_qdrant_client()` | Connects to Qdrant Cloud (`QDRANT_URL`) or local folder (`QDRANT_PATH`) |
| `ensure_collection()` / `recreate_collection()` | Creates collection with cosine distance |
| `upsert_chunks()` | Stores vector + payload (`document_name`, `source_file`, `page`, `text`) |
| `search_chunks()` | Cosine similarity search at runtime |

**Storage:** Collection name = `QDRANT_COLLECTION` (default `hope_bridge_kb`).

---

### Step 5 — `recommendations/indexing.py`

| Function | Role |
|----------|------|
| `index_knowledge_base(recreate=False)` | Orchestrates: load chunks → embed → upsert to Qdrant |

**Command:** `python manage.py index_rag_documents --recreate`

---

### Step 6 — `recommendations/management/commands/index_rag_documents.py`

Django management command wrapper around `index_knowledge_base()`.

### Step 7 — `recommendations/management/commands/check_qdrant.py`

Verifies connection, collection exists, point count, vector dimensions.

---

## Phase B — Online generation (counselor clicks Generate)

### Step 8 — `recommendations/views.py` → `generate_recommendation`

- **URL:** `POST /recommendations/generate/<case_code>/`
- **Auth:** Counselor or Platform Admin only
- **HTMX:** Replaces `#panel-ai-recommendation` with loading overlay, then draft
- Calls `generate_for_case()` in service layer

**Tables read:** `cases_youthcase`, `cases_educationsnapshot`, `cases_intervention`

---

### Step 9 — `recommendations/recommendation_service.py`

| Function | Role |
|----------|------|
| `build_student_context()` | Formats case code, pseudonym, attendance, risk score, prior interventions |
| `generate_for_case()` | Main orchestrator (transactional) |

**Flow inside `generate_for_case()`:**

1. `_assert_supervisor()` — role check
2. `CaseService.cases_for_user()` — regional access check
3. `build_retrieval_query()` — from `rag_service.py`
4. `retrieve_relevant_chunks()` — Qdrant search
5. Branch:
   - No chunks → `insufficient_evidence_payload()` in `llm_service.py`
   - Has chunks → `generate_recommendation()` in `llm_service.py`
   - LLM error → `build_fallback_payload()` in `fallback_service.py`
6. `InterventionRecommendation.objects.create()` — DRAFT status
7. `CaseEvent` + `AuditService.log`

**Tables written:** `recommendations_interventionrecommendation`, `cases_caseevent`, `governance_auditlog`

---

### Step 10 — `recommendations/rag_service.py`

| Function | Role |
|----------|------|
| `build_retrieval_query()` | e.g. *"Youth student intervention guidance for Sidi Bouzid. Concern level: high. Context: …"* |
| `retrieve_relevant_chunks()` | `embed_query()` → `qdrant_service.search_chunks()` top-K (default 5) |
| `format_chunks_for_prompt()` | Formats chunks with `[Source N] Document | File | Page` for LLM prompt |

**No PostgreSQL** — only Qdrant + OpenRouter embedding API.

---

### Step 11 — `recommendations/llm_service.py`

| Function | Role |
|----------|------|
| `generate_recommendation()` | POST to OpenRouter `/chat/completions` |
| `SYSTEM_PROMPT` | Enforces citations-only, no invented policies, JSON output |
| `_post_chat_completion()` | Retries on HTTP 429 (rate limit) |
| `_extract_json()` | Parses LLM response, strips markdown fences |
| `insufficient_evidence_payload()` | Safe response when retrieval returns nothing |

**Model:** `OPENROUTER_MODEL` (settings default: `meta-llama/llama-3.3-70b-instruct:free`).

**Validation:** Output parsed into `RecommendationPayload` (Pydantic).

---

### Step 12 — `recommendations/schemas.py`

| Model | Role |
|-------|------|
| `SourceCitation` | `document_name`, `page`, `source_file`, `excerpt` |
| `RecommendedAction` | `title`, `description`, `priority`, `citations` |
| `RecommendationPayload` | Full draft: summary, actions, justification, `insufficient_evidence` flag |

**Why Pydantic:** Rejects malformed LLM output before it reaches the database.

---

### Step 13 — `recommendations/fallback_service.py`

| Function | Role |
|----------|------|
| `build_fallback_payload()` | Rule-based actions from risk level + attendance + first retrieved chunk |

**When:** OpenRouter timeout, 429 after retries, invalid JSON, missing API key.

**Source label:** `InterventionRecommendation.Source.FALLBACK` — shown in UI.

---

## Phase C — Human review

### Step 14 — `recommendations/views.py` → `approve_recommendation_view` / `reject_recommendation_view`

- **Approve:** `approve_recommendation()` creates `cases_intervention` rows from payload
- **Reject:** Sets status REJECTED with optional notes
- Both write `governance_auditlog`

### Step 15 — `templates/recommendations/partials/ai_panel.html`

UI: Generate button, loading overlay, draft card, citation chips linking to source PDFs.

### Step 16 — `recommendations/views.py` → `source_document`

Serves indexed PDF inline: `/recommendations/sources/?file=03_....pdf&page=2`

---

## Configuration (`hope_youth_tn/settings.py` + `.env`)

| Variable | Purpose |
|----------|---------|
| `OPENROUTER_API_KEY` | LLM + embeddings authentication |
| `OPENROUTER_MODEL` | Chat model for generation |
| `AI_ASSISTANT_DISPLAY_NAME` | UI label (e.g. "Qwen") |
| `QDRANT_URL` / `QDRANT_API_KEY` | Cloud vector DB |
| `QDRANT_PATH` | Local embedded Qdrant (no Docker) |
| `QDRANT_COLLECTION` | Collection name |
| `EMBEDDING_PROVIDER` | `openrouter` or `local` |
| `EMBEDDING_MODEL` | e.g. `openai/text-embedding-3-large` |
| `EMBEDDING_DIMENSIONS` | Must match Qdrant (3072) |
| `RAG_TOP_K` | Number of chunks retrieved (default 5) |
| `RAG_KNOWLEDGE_BASE_DIR` | PDF folder path |

---

## Safety guarantees (exam talking points)

1. **Retrieval boundary** — LLM only sees chunks from Qdrant, not the open internet
2. **Citation enforcement** — System prompt requires sources; `insufficient_evidence` when empty
3. **No autonomous action** — Draft status until counselor approves
4. **No risk/status mutation** — AI never writes to `cases_youthcase.risk_score` or `status`
5. **Audit trail** — Every generate/approve/reject logged in `governance_auditlog`
6. **Fallback** — Deterministic plan if LLM unavailable (demo-safe)
7. **Regional access** — Counselor must have case in scope via `cases_for_user()`

---

## File map (quick reference)

```
recommendations/
├── document_loader.py    # PDF → chunks
├── embeddings.py         # Text → vectors
├── qdrant_service.py     # Vector CRUD + search
├── indexing.py           # Offline pipeline glue
├── rag_service.py        # Query build + retrieve
├── llm_service.py        # OpenRouter chat + JSON parse
├── schemas.py            # Pydantic validation
├── fallback_service.py   # Rule-based backup
├── recommendation_service.py  # Business orchestration
├── models.py             # InterventionRecommendation ORM
├── views.py              # HTTP + HTMX
├── urls.py               # Routes
└── management/commands/
    ├── index_rag_documents.py
    └── check_qdrant.py
```

---

## Sequence diagram (generation)

```mermaid
sequenceDiagram
    participant C as Counselor UI
    participant V as views.py
    participant RS as recommendation_service
    participant RAG as rag_service
    participant E as embeddings.py
    participant Q as Qdrant
    participant LLM as llm_service / OpenRouter
    participant DB as PostgreSQL

    C->>V: POST generate
    V->>RS: generate_for_case()
    RS->>DB: READ case + education
    RS->>RAG: build_retrieval_query()
    RAG->>E: embed_query()
    E->>OpenRouter: /embeddings
    RAG->>Q: search_chunks(top-K)
    Q-->>RAG: protocol chunks
    RS->>LLM: generate_recommendation(chunks)
    LLM->>OpenRouter: /chat/completions
    LLM-->>RS: RecommendationPayload
    RS->>DB: INSERT interventionrecommendation (DRAFT)
    RS->>DB: INSERT caseevent + auditlog
    V-->>C: HTMX render ai_panel.html
```
