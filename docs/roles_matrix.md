# Roles and Permissions Matrix

| Action | Teacher | Counselor | Platform Admin |
|--------|:-------:|:---------:|:--------------:|
| Sign in (email + password) | ✓ | ✓ | ✓ |
| Public self-registration | ✗ | ✗ | ✗ |
| Create / provision user accounts | ✗ | ✗ | ✓ |
| Record case intake (Scenario 1) | ✓ | ✗ | ✗ |
| Import school dataset | ✓ | ✗ | ✗ |
| View own-region cases | ✓ | ✓ | ✓ |
| Validate case / change workflow state | ✗ | ✓ | ✗ |
| Configure risk thresholds | ✗ | ✓ | ✗ |
| Plan interventions & cross-sector referral | ✗ | ✓ | ✗ |
| Health follow-up actions (Scenario 2) | ✗ | ✓ | ✗ |
| Digital wellbeing module (Scenario 3) | ✓ | ✓ | ✗ |
| View audit logs | ✗ | ✗ | ✓ |
| Django admin / system config | ✗ | ✗ | ✓ |
| Override AI recommendation (human-in-the-loop) | ✗ | ✓ | ✓ |

## Business rules (authentication)

- **No public signup** — protects youth-related data from unauthorized account creation.
- **Platform Admin** provisions Teacher and Counselor accounts with email + initial password.
- **First Platform Admin** created via `createsuperuser` (management command).
- **Teachers** and **Counselors** must have an assigned **governorate** (cases and follow-ups scoped to that region).
- **Teachers** see counselor progress alerts on the dashboard for cases in their region.
- **Session timeout:** 30 minutes of inactivity (cookie age + activity middleware).

## Django permissions (custom)

- `accounts.provision_users` — Platform Admin group (future: assign via `post_migrate` signal).
- `accounts.view_audit_logs` — Platform Admin only.
