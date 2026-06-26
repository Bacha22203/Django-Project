# Risk Register — Hope Bridge

Exam Section 16: governance, operational risks, and mitigations.

## Data risks

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Synthetic data mistaken for real records | Misuse in production or privacy breach | Medium | README + UI disclaimer; pseudonym-only model; no real PII fields |
| Data leakage via CSV export | Partial identifier exposure to wrong role | Medium | `core/privacy.redact_identifier()` masks exports for teachers; counselors/admins see full synthetic codes |
| Poor or incomplete intake data | False alerts or missed cases | Medium | CSV schema validation (`ImportValidationError`); required fields on forms; rejection logged in audit |
| Missing context in behavior notes | Over-interpretation of risk score | Medium | Explainable rule engine with human-readable `risk_explanation`; counselor must confirm actions |

## Decision risks

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| False positive alerts | Unnecessary intervention, stigma | Medium | Configurable `RiskPolicy` thresholds; counselor review before intervention |
| False negative (missed dropout risk) | Delayed support | Medium | Multi-signal scoring (attendance, grades, behavior); priority intervention list |
| Unauthorized status change | Wrong workflow state | Low | State machine + role checks in `CaseService`; blocked transitions audited |
| Opaque automated decisions | Loss of trust, exam failure | Low | Rule-based scoring only (Track E foundation); no black-box-only alerts |

## Operational risks

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Service outage / DB unavailable | Platform unusable | Low | `/health/` endpoint returns 503; structured error logs with correlation ID |
| Silent workflow failure | Missed follow-ups without trace | Medium | `HealthService.scan_missed_appointments()`; reminder + audit on missed sessions |
| Unauthorized access | Data viewed or changed by wrong role | Medium | RBAC decorators + service-layer checks; `unauthorized_access_attempt` audit entries |
| Session hijacking / stale sessions | Account misuse | Low | 30-min session, idle timeout middleware, secure cookie flags in production |
| Unlogged high-risk action | No accountability at defense | Medium | Immutable `AuditLog` via `AuditService`; correlation IDs on all critical paths |

## Escalation and human review

- **High concern cases:** appear on counselor priority list; require counselor transition before closure.
- **Missed health sessions:** automatic reminder log + optional cross-sector referral.
- **AI-assisted outputs (Track F, future):** human override required; not implemented for autonomous decisions.

## Limitations

- Synthetic data only; indicators are proxies, not clinical diagnoses.
- No encryption-at-rest in prototype (PostgreSQL access control assumed).
- Async workers not yet deployed; missed-session scan is manual/on-demand from follow-ups page.
