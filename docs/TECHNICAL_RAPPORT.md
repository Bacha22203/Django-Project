# Hope Bridge — Technical Rapport (Full Project Documentation)

**Project:** Hope Bridge — Tunisian Hope and Future for Children and Youth  
**Stack:** Django 5.2 · PostgreSQL · Bootstrap 5 · HTMX · Chart.js · ReportLab · Qdrant · OpenRouter  
**Data policy:** Synthetic youth data only — no real student identities  
**Purpose of this document:** Complete technical reference for oral defense, written rapport, and examiner review.

---

## Table of contents

1. [Executive summary](#1-executive-summary)
2. [Problem statement and objectives](#2-problem-statement-and-objectives)
3. [Project hierarchy and architecture](#3-project-hierarchy-and-architecture)
4. [Technology stack — every library and why](#4-technology-stack--every-library-and-why)
5. [Database schema](#5-database-schema)
6. [Actors, roles, and permissions](#6-actors-roles-and-permissions)
7. [Application modules (detailed)](#7-application-modules-detailed)
8. [Service layer — every service and method purpose](#8-service-layer--every-service-and-method-purpose)
9. [Workflows — step by step with tables touched](#9-workflows--step-by-step-with-tables-touched)
10. [Case state machine](#10-case-state-machine)
11. [RAG and LLM pipeline (Track F)](#11-rag-and-llm-pipeline-track-f)
12. [Security, privacy, and observability](#12-security-privacy-and-observability)
13. [User interface and UX features](#13-user-interface-and-ux-features)
14. [Testing strategy](#14-testing-strategy)
15. [Challenges encountered during development](#15-challenges-encountered-during-development)
16. [Limitations of the current system](#16-limitations-of-the-current-system)
17. [Future perspective — regional health provider discovery (not implemented)](#17-future-perspective--regional-health-provider-discovery-not-implemented)
18. [Conclusion](#18-conclusion)

---

## 1. Executive summary

Hope Bridge is a **web-based decision-support platform** for Tunisian schools and youth counselors. It helps detect early school disengagement (Scenario 1), coordinate health follow-ups and referrals (Scenario 2), and draft AI-assisted support plans grounded in official school protocols (Track F — RAG + LLM).

Three staff roles interact with the system:

| Role | Primary mission |
|------|-----------------|
| **Teacher** | Record synthetic student cases, import CSV data, monitor regional progress |
| **Counselor** | Review cases, change workflow status, plan interventions, schedule follow-ups, approve AI drafts |
| **Platform Admin** | Provision accounts, view national analytics, export operational PDFs |

The platform enforces **role-based access control (RBAC)**, **governorate-scoped data** for teachers and counselors, **immutable audit logs**, and **human-in-the-loop** AI recommendations.

---

## 2. Problem statement and objectives

### Population
- Synthetic youth cases, ages **10–18**
- Priority governorates: Kasserine, Kairouan, Mahdia, Jendouba, Béja, Siliana, Le Kef, Sidi Bouzid, Gafsa, and others

### Problems addressed
1. **School dropout risk** — early warning from attendance, grades, behavior
2. **Fragmented follow-up** — missed counseling sessions and unclear referral trails
3. **Slow intervention planning** — counselors need structured, cited guidance

### Objectives
- End-to-end auditable workflow from intake to closure
- Explainable rule-based risk scoring (not black-box diagnosis mention how the score is calculated based on what)
- Cross-sector referral and appointment tracking
- RAG-grounded AI drafts with mandatory counselor approval
- National dashboard for platform administrators

### Ethics
- Pseudonyms only (e.g. `STU-SID-048`)
- Decision support — **not** clinical or legal authority
- Teachers see masked exports; counselors see full detail within scope

---

## 3. Project hierarchy and architecture

### 3.1 Directory structure

```
Django-Project/
├── hope_youth_tn/          # Project settings, root URLs, WSGI, test_settings
├── accounts/               # Authentication, provisioning, profiles
├── cases/                  # Youth cases, CSV import, risk engine, exports
├── health/                 # Follow-up appointments, cross-sector referrals
├── core/                   # Dashboard, insights, PDFs, middleware, analytics
├── governance/             # Immutable audit log
├── recommendations/        # RAG + LLM AI assistant
├── templates/              # Django HTML templates (Bootstrap + HTMX)
├── static/                 # CSS, JS, images, sample CSV
├── FilesForRAG-Recommendations/  # Protocol PDFs for vector indexing
├── docs/                   # Technical documentation
├── scripts/                # PostgreSQL setup, RAG diagnostics
└── requirements.txt        # Python dependencies
```

### 3.2 Architectural pattern: MVT + Service Layer

```
Browser Request
    ↓
URL Router (urls.py)
    ↓
Middleware (session, auth, correlation ID, cache control)
    ↓
View (views.py) — thin HTTP layer
    ↓
Service (services/*.py) — business logic, permissions, transactions
    ↓
Model (ORM) — PostgreSQL tables
    ↓
Template (HTML) or HttpResponse (CSV/PDF/JSON)
```

**Why a service layer?** Keeps views thin, centralizes permission checks, enables unit testing without HTTP, and satisfies exam Track A (modular architecture).

### 3.3 Request flow diagram

```mermaid
flowchart TB
    subgraph Client
        B[Browser / HTMX]
    end
    subgraph Django
        U[urls.py]
        M[Middleware]
        V[View]
        S[Service]
        ORM[(PostgreSQL)]
        T[Template]
    end
    subgraph External
        Q[(Qdrant)]
        OR[OpenRouter API]
    end
    B --> U --> M --> V --> S --> ORM
    S --> T --> B
    S --> Q
    S --> OR
```

### 3.4 Bounded contexts (apps)

| App | Domain responsibility |
|-----|----------------------|
| `accounts` | Identity, roles, provisioning |
| `cases` | Education early warning, case lifecycle |
| `health` | Follow-ups, referrals |
| `governance` | Security audit trail |
| `recommendations` | AI drafts (RAG + LLM) |
| `core` | Cross-cutting UI, analytics, PDFs, middleware |

---

## 4. Technology stack — every library and why

### 4.1 Core framework

| Library | Version | Why we use it |
|---------|---------|---------------|
| **Django** | 5.1–5.2 | Full-stack web framework: ORM, auth, admin, templates, security middleware — exam requirement |
| **psycopg2-binary** | ≥2.9.9 | PostgreSQL adapter for production-grade relational storage |
| **python-dotenv** | ≥1.0.0 | Load `.env` secrets (DB password, API keys) without hardcoding |
| **Pillow** | ≥10.0.0 | Process user avatar uploads on profile page |

### 4.2 API foundation

| Library | Why |
|---------|-----|
| **djangorestframework** | Installed as Track C foundation; session auth configured for future REST endpoints. Currently the UI is server-rendered templates. |

### 4.3 Validation and data

| Library | Why |
|---------|-----|
| **pydantic** | Validates structured JSON from the LLM (`RecommendationPayload`) before saving to database — prevents malformed AI output |
| **pandas** | Listed in requirements for data-analysis scenarios; CSV import uses stdlib `csv` for simplicity and lighter memory footprint |

### 4.4 AI / RAG (Track F)

| Library | Why |
|---------|-----|
| **httpx** | Modern HTTP client for OpenRouter chat and embedding API calls with timeout control |
| **qdrant-client** | Official client for Qdrant vector database (cloud or local embedded store) |
| **sentence-transformers** | Optional local embeddings when `EMBEDDING_PROVIDER=local` (offline dev without API key) |
| **pypdf** | Extract text from protocol PDFs during RAG indexing |

### 4.5 Reporting and testing

| Library | Why |
|---------|-----|
| **reportlab** | Generate branded PDF exports (case list, case detail, national platform report with charts) |
| **pytest-django** | Automated tests with in-memory SQLite (`test_settings.py`) |

### 4.6 Frontend (CDN — not pip)

| Library | Why |
|---------|-----|
| **Bootstrap 5.3** | Responsive UI, navbar, forms, cards |
| **Bootstrap Icons** | Consistent iconography |
| **HTMX 2.0** | Partial page updates on case detail (status, interventions, AI panel) without full SPA complexity |
| **Chart.js** | Interactive charts on Platform Insights dashboard |

---

## 5. Database schema

### 5.1 PostgreSQL tables

| Table | Primary purpose | Key relationships |
|-------|-----------------|-------------------|
| `accounts_user` | Staff login (email-based) | `role`, `governorate`, `organization_name` |
| `accounts_userprofile` | Avatar, display name, bio | FK → User (1:1) |
| `cases_riskpolicy` | Alert thresholds (medium/high score) | FK → User (`updated_by`) |
| `cases_youthcase` | Main case record | FK → `created_by`, `assigned_counselor` |
| `cases_educationsnapshot` | School signals | OneToOne → YouthCase |
| `cases_intervention` | Support plans | FK → YouthCase, `created_by` |
| `cases_caseevent` | Timeline / audit trail per case | FK → YouthCase, `actor` |
| `health_followupappointment` | Scheduled sessions | FK → YouthCase |
| `health_crosssectorreferral` | Referrals to health/digital sectors | FK → YouthCase |
| `governance_auditlog` | Platform security events | FK → `actor` (nullable) |
| `recommendations_interventionrecommendation` | AI draft JSON + retrieval snapshot | FK → YouthCase |

### 5.2 External store (not PostgreSQL)

| Store | Content |
|-------|---------|
| **Qdrant** collection `hope_bridge_kb` | Vector embeddings of PDF protocol chunks (3072 dimensions with OpenRouter embeddings) |

---

## 6. Actors, roles, and permissions

### 6.1 Teacher

**Can:**
- Sign in, edit profile
- Add case (manual intake) — governorate locked to assigned region
- Import CSV — all rows assigned to teacher's governorate
- View cases, case detail, timeline (read-only on workflow)
- Export CSV/PDF (pseudonyms may be masked)
- View activity log (scoped)
- Receive **navbar + dashboard alerts** when counselors update cases in their region

**Cannot:**
- Change case status
- Add interventions
- Schedule follow-ups or create referrals
- Configure alert thresholds
- Generate or approve AI recommendations
- Provision users or access Platform Insights

### 6.2 Counselor

**Can:**
- View cases **in assigned governorate** (regional scope)
- Transition case status (state machine)
- Add interventions manually
- Schedule follow-ups, scan missed sessions
- Create and accept cross-sector referrals
- Edit **alert levels** (risk policy)
- Generate, approve, reject AI support drafts
- View priority list, risk monitoring

**Cannot:**
- Record new case intake or CSV import
- Provision user accounts

### 6.3 Platform Admin

**Can:**
- Everything counselors can do **nationally** (no governorate filter if not set)
- Provision teachers and counselors
- Staff directory with region/role filters
- Platform Insights dashboard + national PDF export
- Django admin, audit log access
- Record intake/import like a teacher

**Cannot:**
- Public self-registration (blocked)

### 6.4 Permission enforcement layers

1. **URL decorators** — `@role_required`, `@platform_admin_required`
2. **Service layer** — `PermissionError` raised before DB writes
3. **Queryset scoping** — `CaseService.cases_for_user()` filters by role + governorate
4. **State machine** — `can_transition()` validates role per transition
5. **Audit log** — blocked actions recorded with reason

---

## 7. Application modules (detailed)

### 7.1 accounts

| File | Role |
|------|------|
| `models.py` | Custom `User` (email login, role, governorate) + `UserProfile` |
| `views.py` | Login, logout, profile, provision, staff directory |
| `forms.py` | Login, provision, staff filter, profile forms |
| `services.py` | `AccountService.provision_user()`, authenticate |
| `decorators.py` | Role-based view decorators |

### 7.2 cases

| File | Role |
|------|------|
| `models.py` | YouthCase, EducationSnapshot, Intervention, CaseEvent, RiskPolicy |
| `views.py` | List, detail, intake, import, export, activity, risk policy |
| `services/case_service.py` | Intake, transitions, interventions, metrics, teacher alerts |
| `services/import_service.py` | CSV validation and bulk import |
| `services/risk_engine.py` | Rule-based scoring |
| `state_machine.py` | Allowed transitions and roles |
| `case_detail_helpers.py` | HTMX POST handling for case panels |

### 7.3 health

| File | Role |
|------|------|
| `models.py` | FollowUpAppointment, CrossSectorReferral |
| `views.py` | Follow-up list, referrals list |
| `services.py` | HealthService, ReferralService |

### 7.4 core

| File | Role |
|------|------|
| `views.py` | Dashboard, insights, health check, PDF export |
| `analytics_service.py` | National KPI aggregations |
| `pdf_reports.py` | ReportLab PDF builders |
| `middleware.py` | Correlation ID, session timeout, no-cache, friendly errors |
| `context_processors.py` | Branding, nav state, **teacher navbar alerts** |
| `privacy.py` | Export pseudonym redaction |
| `intake_validation.py` | Anonymous pseudonym rules, governorate parsing |

### 7.5 governance

| File | Role |
|------|------|
| `models.py` | AuditLog (immutable) |
| `services.py` | AuditService.log() |

### 7.6 recommendations

| File | Role |
|------|------|
| `document_loader.py` | PDF → text chunks |
| `embeddings.py` | OpenRouter or local embeddings |
| `qdrant_service.py` | Vector CRUD + search |
| `indexing.py` | Offline indexing pipeline |
| `rag_service.py` | Query build + retrieval |
| `llm_service.py` | OpenRouter chat + JSON parse |
| `schemas.py` | Pydantic validation |
| `fallback_service.py` | Rule-based backup |
| `recommendation_service.py` | Generate / approve / reject |
| `views.py` | HTMX endpoints + PDF source viewer |

---

## 8. Service layer — every service and method purpose

### AccountService (`accounts/services.py`)
- `provision_user()` — Create teacher/counselor with governorate, audit log, duplicate email check
- `authenticate_user()` — Email/password authentication wrapper

### CaseService (`cases/services/case_service.py`)
- `get_active_policy()` — Load active RiskPolicy thresholds
- `_next_case_code()` — Generate `YTH-XXX-0001` style codes
- `create_case_from_intake()` — Full intake: case + education + risk + events + audit
- `transition_status()` — State machine transition with CaseEvent + audit
- `add_intervention()` — Manual support plan + optional auto-transition to INTERVENTION
- `cases_for_user()` — Role/governorate scoped queryset
- `cases_for_export()` — Lean queryset for CSV iterator
- `dashboard_metrics()` — KPI counts for dashboard
- `teacher_region_updates()` — Recent counselor actions for teacher alerts
- `teacher_progress_snapshot()` — Cases beyond NEW status in teacher region

### ImportService (`cases/services/import_service.py`)
- `import_education_csv()` — Validate entire file first, then atomic row import
- `_parse_row()` — Row-level schema validation
- `_fail_import()` — Audit failure + teacher-friendly error message

### assess_education_risk (`cases/services/risk_engine.py`)
- Rule-based score from attendance, grade trend, missed days, behavior keywords
- Returns level (low/medium/high), score, explanation, factor breakdown

### HealthService (`health/services.py`)
- `schedule_appointment()` — Create appointment + timeline + optional status → FOLLOW_UP
- `update_appointment_status()` — Mark completed/missed/cancelled
- `scan_missed_appointments()` — Batch mark overdue as missed + reminders
- `dashboard_stats(user)` — Regional or national health KPIs

### ReferralService (`health/services.py`)
- `create_referral()` — Cross-sector referral + status → REFERRAL
- `accept_referral()` — Mark referral accepted

### AuditService (`governance/services.py`)
- `log()` — Append-only audit record with correlation_id, IP, result

### build_platform_insights (`core/analytics_service.py`)
- Aggregates cases, workflow funnel, governorates, AI stats, audit summary for admin charts

### PDF builders (`core/pdf_reports.py`)
- `build_cases_list_pdf()`, `build_case_detail_pdf()`, `build_platform_report_pdf()`

### RAG stack — see Section 11 and `docs/RAG_ARCHITECTURE.md`

---

## 9. Workflows — step by step with tables touched

### 9.1 Authentication

| Step | Action | Tables |
|------|--------|--------|
| 1 | POST `/accounts/login/` | READ `accounts_user` |
| 2 | Session created | Django session store |
| 3 | Audit success/failure | INSERT `governance_auditlog` |

### 9.2 Manual case intake (Teacher)

| Step | Action | Tables |
|------|--------|--------|
| 1 | GET `/cases/intake/` | — |
| 2 | POST form | `CaseService.create_case_from_intake()` |
| 3 | Risk computed | READ `cases_riskpolicy` |
| 4 | Persist | INSERT `cases_youthcase`, `cases_educationsnapshot` |
| 5 | Timeline | INSERT `cases_caseevent` (intake + assessment) |
| 6 | Audit | INSERT `governance_auditlog` |

### 9.3 CSV import (Teacher / Admin)

| Step | Action | Tables |
|------|--------|--------|
| 1 | POST `/cases/import/` | — |
| 2 | Validate headers + all rows | — |
| 3 | Teachers: force governorate | — |
| 4 | Per row: same as intake | Same as 9.2 |
| 5 | On failure | INSERT `governance_auditlog` (failure), **no partial import** |

### 9.4 Counselor case review

| Step | Action | Tables |
|------|--------|--------|
| 1 | GET `/cases/<code>/` | READ case + education + events + interventions |
| 2 | POST status change | UPDATE `cases_youthcase`, INSERT `cases_caseevent`, audit |
| 3 | POST intervention | INSERT `cases_intervention`, event, may transition status |
| 4 | Teacher notified | READ on next page load via `teacher_region_updates()` |

### 9.5 Health follow-up (Counselor)

| Step | Action | Tables |
|------|--------|--------|
| 1 | Schedule on case detail | INSERT `health_followupappointment`, event |
| 2 | May transition | UPDATE case status → FOLLOW_UP |
| 3 | Scan missed | UPDATE appointments, INSERT reminder events |

### 9.6 Cross-sector referral

| Step | Action | Tables |
|------|--------|--------|
| 1 | Create referral | INSERT `health_crosssectorreferral` |
| 2 | Status change | Case → REFERRAL |
| 3 | Accept | UPDATE referral status |

### 9.7 AI recommendation (Counselor)

| Step | Action | Tables / Systems |
|------|--------|------------------|
| 1 | POST generate | READ case data |
| 2 | RAG retrieve | Qdrant search |
| 3 | LLM generate | OpenRouter API |
| 4 | Save draft | INSERT `recommendations_interventionrecommendation` |
| 5 | Approve | UPDATE recommendation, INSERT `cases_intervention` rows |
| 6 | Reject | UPDATE recommendation status |

### 9.8 Platform insights (Admin)

| Step | Action | Tables |
|------|--------|--------|
| 1 | GET `/insights/` | Aggregations across all case tables |
| 2 | PDF export | Same data → ReportLab PDF with charts |

### 9.9 Staff provisioning (Admin)

| Step | Action | Tables |
|------|--------|--------|
| 1 | POST provision form | Duplicate email check |
| 2 | Create user | INSERT `accounts_user` |
| 3 | Audit | INSERT `governance_auditlog` |

---

## 10. Case state machine

```
NEW ──→ IN_REVIEW ──→ INTERVENTION ──→ FOLLOW_UP ──→ CLOSED
  │         │              │              ↑
  │         ├──→ REFERRAL ─┘              │
  │         └──→ FOLLOW_UP ──────────────┘
  └──→ CLOSED
FOLLOW_UP ──→ IN_REVIEW (re-open review)
```

- **Teachers** create cases in `NEW` only
- **Counselors / Admins** perform all transitions
- Invalid transitions raise `PermissionError` and audit `case_transition_blocked`

Implementation: `cases/state_machine.py` + `CaseService.transition_status()`

---

## 11. RAG and LLM pipeline (Track F)

See **`docs/RAG_ARCHITECTURE.md`** for file-by-file execution order.

### Summary

**Offline:** PDFs → chunks → embeddings → Qdrant (`index_rag_documents`)

**Online:** Case context → retrieval query → embed → Qdrant top-5 → OpenRouter LLM → Pydantic validate → DRAFT in PostgreSQL

**Review:** Counselor approves → interventions created; or rejects

### Safety rules
- LLM never modifies `risk_score` or `status`
- Citations must reference retrieved chunks only
- `insufficient_evidence: true` when protocols don't support an answer
- Fallback service when API fails (rate limit, timeout, missing key)
- UI shows friendly loading animation (no technical jargon during wait)

### Model configuration
- **Gateway:** OpenRouter (`OPENROUTER_API_KEY`)
- **Chat model:** `OPENROUTER_MODEL` (default free Llama or `gpt-4o-mini` in `.env`)
- **Display name:** `AI_ASSISTANT_DISPLAY_NAME` (e.g. "Qwen") — cosmetic UI label
- **Embeddings:** `openai/text-embedding-3-large` (3072 dim)

---

## 12. Security, privacy, and observability

### Security (Track B)
- No public registration
- Email + password auth, min 10 characters
- 30-minute session timeout (`SessionActivityMiddleware`)
- CSRF on all POST forms
- Role decorators + service-layer checks
- Export redaction for teachers (`core/privacy.py`)
- Forbidden CSV columns (real name columns rejected)

### Threat model
Documented in `docs/threat_model.md` — STRIDE-style considerations for youth data platform

### Observability (Track D)
- JSON structured logging (`core/logging.py`)
- Correlation ID on every request (`CorrelationIdMiddleware`)
- `/health/` endpoint — returns 503 if PostgreSQL unavailable
- Immutable audit log for login, provisioning, imports, AI actions, blocked access

---

## 13. User interface and UX features

### Regional branding
- Governorate hero images on teacher/counselor dashboards
- KPI cards scoped to region

### Teacher notifications
- **Navbar bell** with badge count — dropdown of counselor updates (status, plans, referrals)
- **Dashboard section** — detailed alert cards + progress table

### Export buttons
- Pill-style gradient buttons (CSV, PDF, activity log)
- Branded PDF reports with Hope Bridge logo

### AI draft UX
- Fun emoji orbit animation (🧠 ✨ 📋 💡) while generating
- Message: *"Preparing a thoughtful support draft…"*
- No technical terms (Qdrant, OpenRouter) shown to end users

### HTMX partial updates
- Case detail panels update without full page reload
- Timeline, status card, records refresh on success

---

## 14. Testing strategy

Run: `pytest` (uses in-memory SQLite via `hope_youth_tn/test_settings.py`)

| Test file | Coverage |
|-----------|----------|
| `accounts/tests/test_auth.py` | Login, provisioning, duplicate email |
| `cases/tests/test_scenario1.py` | CSV import, workflow, regional scoping |
| `cases/tests/test_risk_policy_access.py` | Counselor-only alert levels |
| `health/tests/test_scenario2.py` | Follow-ups, teacher blocked |
| `recommendations/tests/test_recommendations.py` | AI generate/approve, fallback |
| `core/tests/test_pdf_exports.py` | PDF endpoints |
| `core/tests/test_analytics.py` | Insights data integrity |

Failure injection documented in `docs/failure_injection.md`

---

## 15. Challenges encountered during development

| Challenge | Solution |
|-----------|----------|
| PostgreSQL test DB permissions on Windows | In-memory SQLite for tests (`test_settings.py`) |
| Insights charts showing zeros | Fixed double JSON encoding in template |
| Teacher CSV import 500 on governorate mismatch | Force teacher region on import; normalize governorate names |
| Export buttons rendering as plain links | Dedicated `export-buttons.css` loaded after Bootstrap |
| PDF charts on Windows (`renderPM` missing) | ReportLab vector `Flowable` charts instead of PNG |
| LLM HTTP 429 rate limits | Retry logic + deterministic fallback service |
| Missing packages outside venv | Documented `venv\Scripts\activate` workflow in README |
| Duplicate email on provision causing 500 | Form validation + `IntegrityError` handler |
| Counselor national access vs regional need | `cases_for_user()` governorate filter for counselors |

---

## 16. Limitations of the current system

1. **Synthetic data only** — not certified for production PII
2. **Incomplete RAG corpus** — not all 8 protocol PDFs may be indexed
3. **No REST API** — DRF installed but UI is template-driven
4. **Synchronous AI** — generation blocks HTTP request (no Celery worker)
5. **English UI** — no i18n/Arabic interface yet
6. **No mobile app** — responsive web only
7. **Counselor referral targets** — sectors are enum labels, not real provider databases
8. **pandas unused** — listed but CSV uses stdlib

---

## 17. Future perspective — regional health provider discovery (NOT IMPLEMENTED)

### 17.1 Vision

In a future release, we envision a **Regional Provider Discovery** module that helps counselors find **psychiatrists, psychologists, and youth-friendly doctors** in the case's governorate. The counselor would see a ranked list with:

- Provider name and specialty
- Address and contact (phone, email, booking link)
- Aggregated feedback score (where ethically available)
- Reference links (official directory, Google Maps, ministry registry)
- One-click action to **attach provider to a cross-sector referral** on the case

Example user story: *"Case YTH-SID-0042 needs psychiatric evaluation in Sidi Bouzid → counselor opens Provider Discovery → filters by youth psychiatry → selects Dr. X with 4.6★ from 80 reviews → creates referral with pre-filled contact."*

### 17.2 Proposed architecture (conceptual)

```mermaid
flowchart LR
    C[Counselor UI] --> S[ProviderDiscoveryService]
    S --> A[Approved directory API]
    S --> B[Cached scrape job]
    B --> W[Web sources]
    S --> V[Verification layer]
    V --> DB[(providers_cache PostgreSQL)]
    S --> R[ReferralService]
    R --> HC[health_crosssectorreferral]
```

### 17.3 Why this fits Hope Bridge

- Closes the gap between **referral intent** (currently manual text) and **actionable contact**
- Supports cross-sector workflow (Scenario 2 extension)
- Regional scoping already exists — provider search would filter by `case.governorate`

### 17.4 Technical challenges (why we did NOT build it now)

| Challenge | Detail |
|-----------|--------|
| **Legal & ethical** | Scraping Google Reviews or private directories may violate Terms of Service and GDPR-like privacy rules; medical provider data requires verified sources |
| **Data quality** | Web-scraped phone numbers and addresses become stale; wrong contact info in youth mental-health context is harmful |
| **Liability** | Recommending a specific doctor could be interpreted as medical endorsement; platform must disclaim decision support |
| **Tunisia-specific registries** | No single public API for all psychiatrists; Ministry of Health lists may not expose structured data |
| **Youth protection** | Filtering "youth-friendly" providers is subjective; needs human curation, not raw scrape ranking |
| **Rate limiting & blocking** | Sites block scrapers; requires proxies, caching, legal review |
| **Multilingual content** | Arabic/French provider pages need NLP normalization |
| **Maintenance cost** | Scrapers break when websites change HTML structure |
| **Exam scope** | Current project focuses on synthetic data, RAG protocols, and auditable workflow — not production healthcare directories |

### 17.5 Recommended approach if pursued later

1. **Curated allowlist first** — Platform Admin uploads verified CSV of providers per governorate (no scrape)
2. **Optional API integration** — Partner with ministry or NGO directory if API exists
3. **Human review queue** — Counselor-suggested providers pending admin approval before appearing in list
4. **Audit every attachment** — Log which provider was linked to which case and by whom
5. **No autonomous referral** — Counselor must confirm; same human-in-the-loop as AI drafts

**Status in this codebase:** Documented as future work only. **No scraping code, models, or routes were added.**

---

## 18. Conclusion

Hope Bridge demonstrates a **complete Django platform** for youth support workflows: role-based access, governorate scoping, explainable risk scoring, health follow-ups, national analytics, branded PDF exports, and a **RAG-grounded AI assistant** with mandatory human approval.

The architecture follows exam tracks **A** (service layer), **B** (security/privacy), **D** (observability), and **F** (LLM/RAG). Teachers stay informed through regional alerts; counselors work within their assigned region; administrators govern staff and monitor national KPIs.

Future work — especially **verified regional provider directories** — would extend cross-sector referrals but requires legal, ethical, and data-quality frameworks beyond the current academic scope.

---

**Related documents:**
- `docs/RAG_ARCHITECTURE.md` — RAG file-by-file deep dive
- `docs/TECHNICAL_OVERVIEW_FOR_REPORT.md` — Shorter source for Claude prompt generation
- `docs/roles_matrix.md` — Permission matrix
- `docs/state_machine.md` — Case workflow
- `README.md` — Setup and quick start

*Document version: June 2026 — Hope Bridge Django Project*
