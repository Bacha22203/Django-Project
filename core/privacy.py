"""Sensitive-field handling for exports and display (Track B)."""

from core.constants import UserRole


def redact_identifier(value: str, role: str) -> str:
    """
    Mask synthetic student identifiers in exports for roles with limited scope.
    Counselors and admins see full values; teachers get a partial mask.
    """
    # Full access for counselors and admins
    if role in (UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN):
        return value
    # Mask most of the code for teachers
    if not value:
        return ""
    if len(value) <= 4:
        return "****"
    return f"{value[:4]}****"
