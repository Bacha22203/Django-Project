# Case Workflow State Machine (draft)

States apply to **youth support cases** (implemented in upcoming phases).

```
┌─────────┐     validate      ┌────────────┐     plan      ┌────────────────┐
│  NEW    │ ────────────────► │ IN_REVIEW  │ ───────────► │ INTERVENTION   │
└─────────┘                   └────────────┘               └───────┬────────┘
     │                              │                              │
     │ reject (reason)              │ escalate                     │ follow_up
     ▼                              ▼                              ▼
┌─────────┐                   ┌────────────┐               ┌────────────────┐
│ CLOSED  │ ◄──────────────── │  REFERRAL  │ ◄───────────── │   FOLLOW_UP    │
└─────────┘                   └────────────┘               └────────────────┘
```

## States

| State | Meaning |
|-------|---------|
| `new` | Intake recorded, pending counselor review |
| `in_review` | Counselor assessing risk and evidence |
| `intervention` | Active intervention plan |
| `referral` | Cross-sector handoff (school → health / digital support) |
| `follow_up` | Monitoring adherence and re-evaluation |
| `closed` | Case resolved or archived with reason |

## Allowed transitions (summary)

| From | To | Who |
|------|-----|-----|
| new | in_review | Counselor |
| in_review | intervention | Counselor |
| in_review | referral | Counselor |
| in_review | follow_up | Counselor (e.g. health session scheduled) |
| intervention | follow_up | Counselor |
| referral | follow_up | Counselor |
| follow_up | closed | Counselor |
| * | closed | Counselor (with reason) |

Blocked transitions must log **policy reason** in audit trail.

## Scenario mapping

- **Scenario 1 (Education):** intake → assessment → intervention list → export
- **Scenario 2 (Health):** follow_up, missed session → reminder/referral
- **Scenario 3 (Digital):** parallel preventive track linked to case, non-punitive labels
