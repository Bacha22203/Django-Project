# Problem Statement — Hope Bridge

## One-paragraph summary

**Hope Bridge** is a Django platform for Tunisia that supports children and youth (ages 10–18) in **high dropout-risk governorates** (Kasserine, Kairouan, Mahdia, Jendouba, Béja, Siliana, Le Kef, Sidi Bouzid, Gafsa). It targets **school disengagement**, **mental-health follow-up adherence**, and **preventive digital-wellbeing support** through a **cross-sector referral workflow**: Teachers flag early-warning signals → Counselors validate and plan interventions → Health follow-up and digital-behavior modules coordinate next steps. Decision makers are **Teachers**, **Counselors**, and **Platform Admins**; expected value is **faster, explainable interventions** with full audit trails. Success is measured when cases move from intake through assessment to intervention and follow-up with logged actions, blocked unauthorized access, and recoverable failure handling.

## Population

- **Who:** Synthetic youth cases, ages 10–18, in Tunisian interior/western governorates.
- **Context:** Schools, counseling centers, and community support pathways (synthetic data only).

## Problem

- Rising school dropout risk linked to poverty, distance to school, and lack of support services.
- Missed mental-health follow-ups and fragmented communication between school and health actors.
- Youth digital risks requiring **non-punitive**, awareness-oriented support.

## Decision makers

| Role | Uses output for |
|------|-----------------|
| **Teacher** | Recording engagement signals, initiating cases |
| **Counselor** | Validating risk, planning cross-sector interventions |
| **Platform Admin** | Account governance, policy configuration, monitoring |

## Operational workflow (high level)

1. **Intake** — Teacher enters or imports synthetic case data; schema validated.
2. **Assessment** — Rule-based risk scoring with human-readable explanations.
3. **Intervention** — Counselor plans actions; cross-sector referral when needed.
4. **Follow-up** — Health adherence tracking; digital wellbeing check-ins (Scenario 3).
5. **Re-evaluation** — Case state updates; timeline auditable.

## Expected value

- Earlier detection of disengagement in priority regions.
- Improved follow-up adherence and referral traceability.
- Safer, explainable decision support (not autonomous high-impact decisions).

## Validation rules

- Workflow completes only when required transitions are allowed and logged.
- Unauthorized actions are **blocked** and recorded with reason.
- Each scenario includes at least one **failure-injection** case with safe recovery.
- AI-assisted outputs require citations and human override for high-risk actions.

## Data and ethics

- **Synthetic / open data only** — no real personal or medical records.
- Field redaction for sensitive attributes in UI and exports.
- Clear UI disclaimer: decision support, not clinical or legal authority.
