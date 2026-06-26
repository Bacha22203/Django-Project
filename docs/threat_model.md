# Threat Model Summary (Track B)

## Assets

- Youth case records (synthetic but treated as sensitive).
- Authentication credentials and session tokens.
- Audit logs and intervention recommendations.
- OpenRouter API key and LLM prompt/retrieval configuration.

## Abuse cases and mitigations

| Threat | Mitigation |
|--------|------------|
| Unauthorized data access | Role-based decorators; no public signup; session timeout |
| Credential stuffing | Login failure audit; password validators (min 10 chars) |
| Session hijacking | HTTP-only cookies; SameSite=Lax; secure flags in production |
| Privilege escalation | Provision limited to Platform Admin; admin role not self-assignable |
| Sensitive field disclosure | Redaction in exports (planned); governorate-scoped visibility (planned) |
| Incorrect data ingestion | Schema validation + failure injection tests (Scenarios 1–2) |
| Silent workflow failures | Structured JSON logs + correlation IDs + health endpoint |
| Prompt injection (LLM) | Gateway service, allow-lists, output validation (Track F phase) |
| Autonomous high-impact decisions | Human override required; UI disclaimer |

## Auditability

All login, logout, provisioning, and blocked access events are stored in `governance.AuditLog` with correlation id, actor role, result, and reason.
