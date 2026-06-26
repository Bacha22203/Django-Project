# Failure Injection Evidence — Tracks B & D

Reproducible controlled failures with safe recovery. Run: `pytest -v`

## Scenario 1 — Education early warning

| Failure | Trigger | Expected recovery | Test |
|---------|---------|-------------------|------|
| Malformed CSV | Missing required columns | `ImportValidationError`; no partial import; audit `csv_import_failed` | `cases/tests/test_scenario1.py::TestCsvImport::test_malformed_csv_raises` |
| Teacher status change | Teacher calls `transition_status` | `PermissionError`; case unchanged | `TestWorkflow::test_teacher_cannot_transition` |
| Unauthorized view | Teacher hits counselor-only view | HTTP 403; audit `unauthorized_access_attempt` | `accounts/tests/test_auth.py` |

## Scenario 2 — Health follow-up

| Failure | Trigger | Expected recovery | Test |
|---------|---------|-------------------|------|
| Teacher schedules session | `HealthService.schedule_appointment` as teacher | `PermissionError`; no appointment created | `health/tests/test_scenario2.py::TestScenario2Security::test_teacher_cannot_schedule_appointment` |
| Teacher opens follow-ups page | GET `/health/follow-ups/` as teacher | HTTP 403; blocked audit entry | `test_teacher_blocked_from_follow_up_list` |
| Overdue session | Past `scheduled_at` + scan | Marked missed; reminder audit + timeline event | `test_scan_missed_appointments` |
| Duplicate scan | Already reminded appointment | Scan returns 0; no duplicate storm | `test_scan_skips_already_reminded` |

## Observability

- All blocked actions include `correlation_id` when request middleware is active.
- Health endpoint: stop PostgreSQL → `GET /health/` returns 503 with `"database": "unavailable"`.
- JSON logs: see `core/logging.py` and `LOGGING` in `hope_youth_tn/settings.py`.

## Manual demo script

1. Sign in as **Teacher** → try **Follow-ups** nav (counselor only) → expect permission denied.
2. Sign in as **Counselor** → open case → schedule session in the past → **Follow-ups** → **Scan missed** → verify reminder on case timeline.
3. **Import file** with wrong columns → error message, no new cases.
