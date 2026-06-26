"""Intake validation: anonymized pseudonyms only (Track B / exam ethics)."""

import re
import unicodedata

from core.constants import Governorate

# Extra CSV columns that would expose identity — reject file immediately
FORBIDDEN_NAME_COLUMNS = {
    "name",
    "first_name",
    "last_name",
    "full_name",
    "student_name",
    "real_name",
    "nom",
    "prenom",
    "nom_eleve",
    "nom_prenom",
}

_CODE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_.]{2,63}$")
_NAME_LIKE_SPACES = re.compile(r"^[A-Za-zÀ-ÿ]{2,}(?:\s+[A-Za-zÀ-ÿ]{2,})+$")


def validate_pseudonym_anonymous(pseudonym: str) -> str:
    """
    Ensure pseudonym is a synthetic code, not a real person's name.
    Raises ValueError with a user-facing message when invalid.
    """
    # Reject empty values, real names, and weak codes
    value = (pseudonym or "").strip()
    if not value:
        raise ValueError("Student code is required.")

    if " " in value:
        raise ValueError(
            "Use an anonymized code (e.g. STU-SID-048), not a real name with spaces."
        )

    if _NAME_LIKE_SPACES.match(value):
        raise ValueError(
            "Use an anonymized code (e.g. STU-SID-048), not a real name."
        )

    if not _CODE_PATTERN.match(value):
        raise ValueError(
            "Student code may only contain letters, numbers, hyphens, dots, or underscores."
        )

    # Code must look like a reference, not a real name
    # Code must look like a reference, not a real name
    lower = value.lower()
    has_digit = any(c.isdigit() for c in value)
    has_hyphen = "-" in value
    known_prefix = lower.startswith(("stu", "syn", "synth", "yth", "csv", "std"))

    if not (has_digit or known_prefix or (has_hyphen and len(value) >= 5)):
        raise ValueError(
            "Student code must look like a reference (e.g. STU-SID-048), not a personal name."
        )

    return value


def _normalize_lookup_key(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value.strip().lower())
    ascii_only = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return ascii_only.replace(" ", "_").replace("-", "_")


def resolve_governorate_code(value: str) -> str:
    """Map a CSV governorate value (code or label) to a Governorate choice code."""
    raw = (value or "").strip()
    if not raw:
        raise ValueError("governorate is required")

    # Match by code or by display label
    normalized = _normalize_lookup_key(raw)
    valid_codes = {code for code, _ in Governorate.choices}
    if normalized in valid_codes:
        return normalized

    for code, label in Governorate.choices:
        if _normalize_lookup_key(label) == normalized:
            return code
        if label.strip().lower() == raw.lower():
            return code

    raise ValueError(
        f"Unknown governorate '{raw}'. Use a region code such as sidi_bouzid or Kasserine."
    )


def reject_forbidden_csv_headers(headers: set[str]) -> None:
    """Raise ValueError if CSV contains columns that invite real names."""
    forbidden = headers & FORBIDDEN_NAME_COLUMNS
    if forbidden:
        raise ValueError(
            f"File must not include identity columns: {', '.join(sorted(forbidden))}. "
            "Use pseudonym only."
        )
