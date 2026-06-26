# Data Dictionary — Scenario 1 (Education early warning)

Synthetic data only. No real student identities.

## CSV import columns

| Column | Type | Rules |
|--------|------|-------|
| pseudonym | string | Synthetic code, not a real name |
| age | integer | 10–18 |
| governorate | string | Lowercase code, e.g. `kasserine`, `kairouan` |
| school_name | string | Institution label |
| attendance_rate | decimal | 0–100 (percent) |
| grade_trend | enum | `improving`, `stable`, `declining` |
| missed_days_last_term | integer | ≥ 0 |
| behavior_notes | text | Observable facts, non-stigmatizing |
| support_sessions_count | integer | Optional, default 0 |

## Risk score (rule-based)

| Indicator | Points |
|-----------|--------|
| Attendance &lt; 70% | +30 |
| Attendance 70–85% | +15 |
| Grade trend declining | +25 |
| Missed days &gt; 15 | +25 |
| Missed days 9–15 | +15 |
| Behavior keywords | +15 |

Thresholds configurable in **Risk policy** (Counselor / Admin).

## Sample file

`static/data/sample_school_data.csv`
