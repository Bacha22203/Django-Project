"""Map exceptions to counselor-friendly messages — never expose stack traces or API details."""

from django.core.exceptions import PermissionDenied

GENERIC_FAILURE = (
    "Something went wrong on our side. Please try again in a few minutes."
)
PERMISSION_DENIED = "You do not have permission to do that."

# Friendly messages for each screen or action
CONTEXT_MESSAGES = {
    "general": GENERIC_FAILURE,
    "recommendation_generate": (
        "We could not prepare a support draft right now. "
        "Please try again in a few minutes."
    ),
    "recommendation_approve": (
        "We could not save this draft. Please review it and try again."
    ),
    "recommendation_reject": (
        "We could not reject this draft. Please try again."
    ),
    "case_action": (
        "We could not save your changes. Please check the form and try again."
    ),
    "case_intake": (
        "We could not create this case. Please check the form and try again."
    ),
    "csv_import": (
        "We could not import this file. Please check the format and try again."
    ),
    "provision_user": (
        "We could not create this account. Please check the details and try again."
    ),
    "profile": "We could not update your profile. Please try again.",
}

# Words that mean the error is too technical to show users
_TECHNICAL_MARKERS = (
    "errno",
    "traceback",
    "exception",
    "api failed",
    "api error",
    "http/",
    "http ",
    "getaddrinfo",
    "connection refused",
    "connection error",
    "timed out",
    "timeout",
    "openrouter",
    "qdrant",
    "embedding",
    "runtimeerror",
    "jsondecode",
    "validationerror",
    "validation error",
    "invalid llm",
    "recommendationpayload",
    "keyerror",
    "attributeerror",
    "typeerror",
    "importerror",
    "modulenotfound",
    "programmingerror",
    "integrityerror",
    "operationalerror",
    "status code",
    "429",
    "500",
    "502",
    "503",
    ".py",
    "line ",
    "{",
    "}",
    "::",
    "0x",
)


class UserFacingError(Exception):
    """Raise when you already have a message safe to show in the UI."""

    def __init__(self, user_message: str):
        self.user_message = user_message
        super().__init__(user_message)


def _is_safe_user_message(text: str) -> bool:
    if not text or len(text) > 300:
        return False
    lowered = text.lower()
    return not any(marker in lowered for marker in _TECHNICAL_MARKERS)


def _import_validation_type():
    try:
        from cases.services.import_service import ImportValidationError

        return ImportValidationError
    except ImportError:
        return None


def _recommendation_permission_type():
    try:
        from recommendations.recommendation_service import RecommendationPermissionError

        return RecommendationPermissionError
    except ImportError:
        return None


def friendly_error_message(exc: BaseException, *, context: str = "general") -> str:
    """
    Return text safe to show counselors and teachers.
    Technical detail stays in server logs only.
    """
    # Use the message we already prepared for the user
    if isinstance(exc, UserFacingError):
        return exc.user_message

    if isinstance(exc, (PermissionError, PermissionDenied)):
        return str(exc).strip() or PERMISSION_DENIED

    import_validation = _import_validation_type()
    if import_validation and isinstance(exc, import_validation):
        return str(exc).strip() or CONTEXT_MESSAGES.get(context, GENERIC_FAILURE)

    recommendation_permission = _recommendation_permission_type()
    if recommendation_permission and isinstance(exc, recommendation_permission):
        return str(exc).strip() or PERMISSION_DENIED

    # Fall back to a generic message if the error looks technical
    text = str(exc).strip()
    if _is_safe_user_message(text):
        return text

    return CONTEXT_MESSAGES.get(context, GENERIC_FAILURE)
