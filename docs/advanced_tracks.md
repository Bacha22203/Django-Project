# Advanced Tracks — Evidence Plan

Exam requires **≥ 2 tracks**. This project targets **A, B, D** (primary) and **F** (deferred).

## Track A — Architecture and performance (primary)

| Evidence | Status |
|----------|--------|
| Service layer (`accounts/`, `cases/services/`, `health/services.py`, `governance/`) | ✓ |
| Bounded contexts: `accounts`, `governance`, `cases`, `health`, `core` | ✓ |
| State machine (`cases/state_machine.py`) | ✓ |
| ORM indexes + `select_related` / `prefetch_related` | ✓ |
| ORM documentation (`docs/orm_optimization.md`) | ✓ |
| Optional async worker | Not implemented (documented as optional) |

## Track B — Security and privacy (primary)

| Evidence | Status |
|----------|--------|
| Threat model (`docs/threat_model.md`) | ✓ |
| Risk register (`docs/risk_register.md`) | ✓ |
| Email auth, 30-min session, no public signup | ✓ |
| Role decorators + service-layer permission checks | ✓ |
| Export redaction (`core/privacy.py`, `test_export_privacy.py`) | ✓ |
| Immutable audit log | ✓ |
| Unauthorized access blocked + logged | ✓ |

## Track D — Observability and reliability (primary)

| Evidence | Status |
|----------|--------|
| JSON structured logs + correlation ID middleware | ✓ |
| `/health/` endpoint (DB check, 503 on failure) | ✓ |
| Failure injection tests + doc (`docs/failure_injection.md`) | ✓ |
| Audit entries carry `correlation_id` | ✓ |

## Track F — LLM / RAG (OpenRouter)

| Evidence | Status |
|----------|--------|
| Gateway service boundary (`recommendations/llm_service.py`) | ✓ |
| Qdrant retrieval + embeddings | ✓ |
| Pydantic structured outputs | ✓ |
| Human-in-the-loop approve/reject | ✓ |
| UI citations + PDF links | ✓ |
| Deterministic fallback on LLM failure | ✓ |
| Evaluation / tests (`recommendations/tests/`) | ✓ |

See `docs/rag_setup.md` for indexing and configuration.
