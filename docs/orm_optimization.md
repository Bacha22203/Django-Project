# ORM Optimization Evidence — Track A

## Index rationale

| Model | Index | Query pattern |
|-------|-------|---------------|
| `YouthCase` | `(status, risk_level)` | Dashboard filters, intervention priority list |
| `YouthCase` | `(governorate, status)` | Teacher governorate-scoped case list |
| `YouthCase` | `case_code`, `risk_level`, `created_at` | Detail lookup, sorting |
| `AuditLog` | `(actor, timestamp)` | User activity review |
| `AuditLog` | `(action, result)` | Security / failure reports |
| `FollowUpAppointment` | `(status, scheduled_at)` | Missed-session scan, follow-up list |
| `FollowUpAppointment` | `(case, status)` | Case detail appointments panel |

## N+1 removal

`CaseService.cases_for_user()` uses:

```python
YouthCase.objects.select_related("created_by", "assigned_counselor", "education")
    .prefetch_related("events", "interventions")
```

Case detail view adds `case.events.select_related("actor")`.

Follow-up list uses `select_related("case", "created_by")`.

Missed-session scan uses `select_related("case")`.

CSV export uses `qs.iterator()` to avoid loading all rows into memory.

## Verification commands (PostgreSQL)

After `python manage.py migrate`, run in `psql` or Django shell:

```sql
EXPLAIN ANALYZE
SELECT * FROM cases_youthcase
WHERE status = 'new' AND risk_level = 'high';
```

```sql
EXPLAIN ANALYZE
SELECT * FROM health_followupappointment
WHERE status = 'scheduled' AND scheduled_at < NOW() AND reminder_sent = false;
```

Expect index scans on composite indexes when data volume grows.

## Optional (not implemented)

- Async Celery worker for scheduled missed-session scan
- Query result caching for dashboard KPIs
- Pagination on case list (currently capped at 100 in view)
