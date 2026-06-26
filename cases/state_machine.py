"""Explicit case workflow transitions (auditable, per exam spec)."""

from cases.models import CaseStatus

# Allowed transitions: from_state -> {to_states}
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    CaseStatus.NEW: {CaseStatus.IN_REVIEW, CaseStatus.CLOSED},
    CaseStatus.IN_REVIEW: {
        CaseStatus.INTERVENTION,
        CaseStatus.REFERRAL,
        CaseStatus.FOLLOW_UP,
        CaseStatus.CLOSED,
    },
    CaseStatus.INTERVENTION: {CaseStatus.FOLLOW_UP, CaseStatus.REFERRAL, CaseStatus.CLOSED},
    CaseStatus.REFERRAL: {CaseStatus.FOLLOW_UP, CaseStatus.CLOSED},
    CaseStatus.FOLLOW_UP: {CaseStatus.CLOSED, CaseStatus.IN_REVIEW},
    CaseStatus.CLOSED: set(),
}

# Who may trigger each transition (role values from UserRole)
TRANSITION_ROLES: dict[tuple[str, str], set[str]] = {
    (CaseStatus.NEW, CaseStatus.IN_REVIEW): {"counselor", "platform_admin"},
    (CaseStatus.NEW, CaseStatus.CLOSED): {"counselor", "platform_admin"},
    (CaseStatus.IN_REVIEW, CaseStatus.INTERVENTION): {"counselor", "platform_admin"},
    (CaseStatus.IN_REVIEW, CaseStatus.REFERRAL): {"counselor", "platform_admin"},
    (CaseStatus.IN_REVIEW, CaseStatus.FOLLOW_UP): {"counselor", "platform_admin"},
    (CaseStatus.IN_REVIEW, CaseStatus.CLOSED): {"counselor", "platform_admin"},
    (CaseStatus.INTERVENTION, CaseStatus.FOLLOW_UP): {"counselor", "platform_admin"},
    (CaseStatus.INTERVENTION, CaseStatus.REFERRAL): {"counselor", "platform_admin"},
    (CaseStatus.INTERVENTION, CaseStatus.CLOSED): {"counselor", "platform_admin"},
    (CaseStatus.REFERRAL, CaseStatus.FOLLOW_UP): {"counselor", "platform_admin"},
    (CaseStatus.REFERRAL, CaseStatus.CLOSED): {"counselor", "platform_admin"},
    (CaseStatus.FOLLOW_UP, CaseStatus.CLOSED): {"counselor", "platform_admin"},
    (CaseStatus.FOLLOW_UP, CaseStatus.IN_REVIEW): {"counselor", "platform_admin"},
}


# Check if a user role may move a case from one status to another
def can_transition(from_state: str, to_state: str, role: str) -> tuple[bool, str]:
    if to_state not in ALLOWED_TRANSITIONS.get(from_state, set()):
        return False, f"Transition from '{from_state}' to '{to_state}' is not allowed."
    allowed_roles = TRANSITION_ROLES.get((from_state, to_state), set())
    if role not in allowed_roles:
        return False, f"Role '{role}' cannot move case from '{from_state}' to '{to_state}'."
    return True, ""
