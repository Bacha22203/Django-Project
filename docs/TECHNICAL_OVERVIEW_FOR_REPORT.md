# Hope Bridge — Technical Overview (Report Source Document)

> Use this document as input when asking Claude (or another LLM) to generate a formal technical rapport.  
> Project: **Hope Bridge** — Django 5.2 youth support platform for Tunisia (synthetic data only).

---

## 1. Project purpose

Hope Bridge helps schools and counselors support young people (ages 10–18) in high dropout-risk Tunisian governorates. Teachers record school warning signals. Counselors review cases, plan interventions, schedule follow-ups, and use an AI assistant (RAG + LLM) to draft support plans — always with human approval.

**Ethics:** Synthetic / anonymized data only. Decision support, not clinical diagnosis.

---

## 2. How Django works (general)

Django follows **MVT** (Model–View–Template):

| Layer | Role in Django | Our project |
|-------|----------------|-------------|
| **Model** | Database tables as Python classes | `cases/models.py`, `accounts/models.py`, etc. |
| **View** | Business logic + HTTP request/response | `cases/views.py`, `core/views.py` |
| **Template** | HTML rendered for the browser | `templates/` |
| **URL** | Maps URLs to views | `*/urls.py` |
| **Service** | Extra layer (not Django built-in) | `cases/services/`, `health/services.py` — keeps views thin |

**Request flow:** Browser → `urls.py` → **middleware** (session, auth, correlation ID) → **view** → **service** → **ORM/models** → PostgreSQL → **template** → HTML response.

---

## 3. Project structure

```
hope_youth_tn/          # Settings, root URLs, WSGI
accounts/               # Users, login, provisioning
cases/                  # Youth cases, CSV import, risk engine, exports
health/                 # Follow-ups, referrals
core/                   # Dashboard, insights, PDFs, middleware (no models)
governance/             # Audit logs
recommendations/        # RAG + LLM AI drafts
templates/              # HTML (Bootstrap 5 + HTMX)
static/                 # CSS, JS, images, sample CSV
FilesForRAG-Recommendations/  # Protocol PDFs for vector search
docs/                   # Technical documentation
```

---

## 4. Database tables (models)

| Table (app) | Purpose | Key fields / links |
|-------------|---------|-------------------|
| `accounts_user` | Staff accounts | email, role, governorate, organization_name |
| `accounts_userprofile` | Profile extras | avatar, display_name, phone, bio → User |
| `cases_riskpolicy` | Alert thresholds | medium_threshold, high_threshold, is_active |
| `cases_youthcase` | Main case record | case_code, pseudonym, age, governorate, status, risk_level, risk_score → created_by, assigned_counselor |
| `cases_educationsnapshot` | School signals | attendance, grade_trend, missed_days, behavior_notes → YouthCase (1:1) |
| `cases_intervention` | Support plans | title, explanation, priority → YouthCase, created_by |
| `cases_caseevent` | Timeline / history | event_type, description, metadata (JSON) → YouthCase, actor |
| `health_followupappointment` | Sessions | scheduled_at, status, reminder_sent → YouthCase |
| `health_crosssectorreferral` | Referrals | from_sector, to_sector, reason, status → YouthCase |
| `governance_auditlog` | Security audit | action, result, reason, correlation_id → actor |
| `recommendations_interventionrecommendation` | AI drafts | status, source (llm/fallback), payload (JSON), retrieval_snapshot → YouthCase |

**External vector DB (not PostgreSQL):** Qdrant collection `hope_bridge_kb` stores embedded PDF chunks.

---

## 5. Actors — permissions matrix

### Teacher
| Can do | Cannot do |
|--------|-----------|
| Login, view profile | Create other user accounts |
| Add case (manual intake) in **own governorate only** | Change case workflow status |
| Import CSV (rows forced to own governorate) | Access counselor-only pages (follow-ups, referrals) |
| View cases in own region | Configure alert thresholds |
| Export CSV/PDF (student codes masked) | Generate or approve AI recommendations |
| View activity log | Access platform insights / national admin tools |

### Counselor
| Can do | Cannot do |
|--------|-----------|
| View cases (scoped to governorate if set) | Record new case intake or CSV import |
| Change case status (state machine) | Provision user accounts |
| Add interventions manually | Django admin (by default) |
| Schedule follow-ups, create referrals | — |
| Priority list, risk monitoring | — |
| **Configure alert levels** (risk policy) | — |
| Generate / approve / reject AI drafts | — |

### Platform Admin
| Can do | Cannot do |
|--------|-----------|
| Everything counselors can do (nationally) | — |
| Provision teachers and counselors | Public self-registration (blocked) |
| Platform Insights dashboard + national PDF | — |
| Django admin, audit logs | — |
| Record intake / import (like teacher) | — |

---

## 6. Case workflow (state machine)

```
NEW → IN_REVIEW → INTERVENTION / REFERRAL / FOLLOW_UP → CLOSED
         ↑__________________________________|
```

- Only **counselor** and **platform_admin** may transition status.
- Teachers create cases in `NEW` only.
- Transitions enforced in `cases/state_machine.py` and `CaseService.transition_status()`.

**Tables touched on status change:** `cases_youthcase`, `cases_caseevent`, `governance_auditlog`.

---

## 7. Main workflows with database tables

### A. Manual case intake (Teacher)
1. `GET /cases/intake/` → form (governorate locked for teacher)
2. `POST` → `CaseService.create_case_from_intake()`
3. **Writes:** `cases_youthcase`, `cases_educationsnapshot`, `cases_caseevent` (×2), `governance_auditlog`
4. Risk score computed by `risk_engine.py` using active `cases_riskpolicy`

### B. CSV import (Teacher / Admin)
1. `POST /cases/import/` → `ImportService.import_education_csv()`
2. Validates headers, pseudonym anonymity, row schema
3. Teachers: all rows assigned to `actor.governorate`
4. Per row: same tables as manual intake
5. On failure: `governance_auditlog` (`csv_import_failed`), no partial import

### C. Case review (Counselor)
1. `GET /cases/<code>/` → case detail with HTMX panels
2. Status update → `CaseService.transition_status()` → `cases_youthcase`, `cases_caseevent`, `governance_auditlog`
3. Add intervention → `cases_intervention`, `cases_caseevent`

### D. Health follow-up (Counselor)
1. Schedule on case detail → `HealthService.schedule_appointment()` → `health_followupappointment`, `cases_caseevent`
2. Scan missed → updates `health_followupappointment.status`, reminder flags, timeline events
3. Referral → `health_crosssectorreferral`, may trigger case status → `REFERRAL`

### E. AI recommendation (Counselor) — see RAG section
1. Generate → `recommendations_interventionrecommendation` (DRAFT), `cases_caseevent`, `governance_auditlog`
2. Approve → status APPROVED, creates `cases_intervention` rows
3. Reject → status REJECTED

### F. Platform insights (Admin)
1. `GET /insights/` → `build_platform_insights()` aggregates from PostgreSQL
2. PDF export → `build_platform_report_pdf()` (ReportLab, charts from live data)

### G. Exports
- CSV: `cases_youthcase` (+ redaction via `core/privacy.py` for teachers)
- PDF: ReportLab reports with logo, tables, charts (admin platform report)

---

## 8. RAG workflow (step by step)

### Phase 1 — Offline indexing (one-time / on document update)

| Step | Code | Storage |
|------|------|---------|
| 1. Load PDFs | `recommendations/document_loader.py` | Files in `FilesForRAG-Recommendations/` (01–08 protocols) |
| 2. Chunk text | ~450 words, 80 overlap per page | In memory |
| 3. Embed chunks | `recommendations/embeddings.py` → OpenRouter `text-embedding-3-large` (3072 dims) | Vectors |
| 4. Upsert | `recommendations/qdrant_service.py` | **Qdrant** collection `hope_bridge_kb` |
| Command | `python manage.py index_rag_documents --recreate` | — |

**PostgreSQL tables:** none during indexing (only Qdrant).

### Phase 2 — Online retrieval + generation (counselor clicks Generate)

| Step | Action | Tables / systems |
|------|--------|------------------|
| 1 | Counselor opens case (medium/high risk, not closed) | Read `cases_youthcase`, `cases_educationsnapshot` |
| 2 | `build_student_context()` | Read case + interventions |
| 3 | `build_retrieval_query()` | String from risk + governorate + explanation |
| 4 | `embed_query()` | OpenRouter embeddings API |
| 5 | `qdrant_service.search_chunks()` top-K=5 | **Qdrant** cosine search |
| 6a | No chunks → `insufficient_evidence_payload()` | No LLM call |
| 6b | Has chunks → `llm_service.generate_recommendation()` | OpenRouter chat API |
| 6c | LLM fails → `fallback_service.build_fallback_payload()` | Rule-based draft |
| 7 | Save draft | **INSERT** `recommendations_interventionrecommendation`, `cases_caseevent`, `governance_auditlog` |

### Phase 3 — Human review

| Action | Tables |
|--------|--------|
| Approve | UPDATE `recommendations_interventionrecommendation`; INSERT `cases_intervention` (each action); `cases_caseevent`; `governance_auditlog` |
| Reject | UPDATE recommendation status; `governance_auditlog` |
| View source PDF | `GET /recommendations/sources/?file=...&page=...` (serves indexed PDF) |

### Safety rules (code-enforced)
- LLM never changes `risk_score` or `status`
- Citations must come from retrieved chunks only
- `insufficient_evidence: true` when protocols don't support an answer
- UI shows `AI_ASSISTANT_DISPLAY_NAME` (e.g. "Qwen") — cosmetic label, not the API model id

---

## 9. LLM model choice

| Setting | Value | Why |
|---------|-------|-----|
| Gateway | **OpenRouter** | Single API for multiple models; exam Track F requirement |
| Default model | `meta-llama/llama-3.3-70b-instruct:free` (settings) or `openai/gpt-4o-mini` (.env.example) | Free tier for demos; gpt-4o-mini for reliability when rate-limited |
| Display name | `AI_ASSISTANT_DISPLAY_NAME=Qwen` | Friendly UI label for counselors |
| Embeddings | `openai/text-embedding-3-large` (3072 dim) | Matches Qdrant Cloud vector size; strong semantic search |
| Output format | Pydantic `RecommendationPayload` JSON | Structured, validated actions + citations |
| Fallback | Rule-based `fallback_service.py` | Works when API key missing, 429 rate limit, or timeout |

**Why not local LLM only:** OpenRouter avoids GPU setup; fallback covers outages.

---

## 10. Middleware and cross-cutting concerns

| Middleware | Purpose |
|------------|---------|
| `CorrelationIdMiddleware` | Request tracing in logs and audit |
| `SessionActivityMiddleware` | 30-minute idle logout |
| `NoCacheAuthenticatedMiddleware` | Prevents back-button after logout |
| `FriendlyErrorMiddleware` | User-friendly error pages |

Logging: JSON format (`core/logging.py`). Health: `GET /health/` checks PostgreSQL.

---

## 11. Templates and frontend

- **Base:** `templates/base.html` — Bootstrap 5, Bootstrap Icons, HTMX
- **CSS:** `static/css/main.css`, `export-buttons.css`, `insights.css`
- **JS:** `hope-bridge.js` (navbar, animations), `insights.js` (Chart.js)
- **HTMX:** Case detail panels update without full page reload (`cases/partials/`)

---

## 12. Limitations

| Area | Limitation |
|------|------------|
| Data | Synthetic only; not production-ready for real student PII |
| AI | Requires OpenRouter + Qdrant setup; incomplete PDF set (3/8 protocols indexed) |
| API | Django REST Framework installed but no public REST API yet |
| Async | No Celery/background workers; imports and PDFs run synchronously |
| Digital wellbeing | Scenario 3 referenced in docs but not fully implemented |
| i18n | UI in English only |
| Scale | Single-server; no horizontal scaling config |
| RAG | English/French PDFs; retrieval quality depends on indexed documents |

---

## 13. Challenges and obstacles faced (development)

1. **PostgreSQL vs SQLite for tests** — Test DB permissions on Windows; solved with `hope_youth_tn/test_settings.py` (in-memory SQLite).
2. **Insights dashboard blank charts** — Double JSON encoding in template; fixed by passing dict directly to `json_script`.
3. **Teacher CSV import 500** — Governorate mismatch (CSV region vs teacher assignment); fixed by forcing teacher region + governorate name normalization.
4. **Export button styling** — Bootstrap link styles overrode custom CSS; fixed with dedicated `export-buttons.css` and `!important` selectors.
5. **PDF charts** — `renderPM` unavailable on some Windows setups; switched to vector `Flowable` charts in ReportLab.
6. **LLM rate limits** — Free OpenRouter models return HTTP 429; retry logic + deterministic fallback.
7. **Virtual environment** — Missing `reportlab` when running outside `venv`; documented activate-first workflow in README.
8. **Role confusion on risk policy** — Alert thresholds moved to counselor-only per exam spec.

---

## 14. Key URL map

| URL | View | Roles |
|-----|------|-------|
| `/` | Dashboard | All authenticated |
| `/cases/` | Case list | All |
| `/cases/intake/` | New case | Teacher, Admin |
| `/cases/import/` | CSV import | Teacher, Admin |
| `/cases/<code>/` | Case detail | Scoped by role |
| `/cases/risk-policy/` | Alert levels | Counselor only |
| `/health/follow-ups/` | Follow-ups | Counselor, Admin |
| `/insights/` | Platform insights | Admin |
| `/recommendations/generate/<code>/` | AI generate | Counselor, Admin |
| `/accounts/admin/provision-user/` | Add staff | Admin |

---

## 15. Testing

```powershell
.\venv\Scripts\Activate.ps1
pytest
```

Key test files: `cases/tests/test_scenario1.py`, `recommendations/tests/`, `core/tests/test_pdf_exports.py`, `accounts/tests/test_auth.py`.

---

## 16. Prompt template for Claude (copy below)

```
You are writing a formal technical rapport (in French or English — specify) for an academic jury about the Hope Bridge Django project.

Use the attached TECHNICAL_OVERVIEW_FOR_REPORT.md as the single source of truth.

Structure the rapport as:
1. Executive summary (1 page)
2. Problem statement and objectives
3. Architecture (MVT, apps, service layer, database schema diagram description)
4. Security and roles (RBAC matrix)
5. Scenario 1: Education early warning (workflow + tables)
6. Scenario 2: Health follow-up
7. Track F: RAG + LLM (indexing, retrieval, generation, human-in-the-loop) with a sequence diagram
8. Observability (audit, correlation ID, health endpoint)
9. Limitations and future work
10. Challenges encountered and solutions
11. Conclusion

Style: professional, clear, suitable for oral defense. Include tables and mermaid diagrams where helpful. Do not invent features not described in the source document.
```

---

*Generated for Hope Bridge project documentation — update when major features change.*
