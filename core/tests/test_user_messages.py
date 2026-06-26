import pytest
from django.core.exceptions import PermissionDenied

from core.user_messages import (
    UserFacingError,
    friendly_error_message,
)
from cases.services.import_service import ImportValidationError


class TestFriendlyErrorMessage:
    def test_user_facing_error(self):
        exc = UserFacingError("Please try again later.")
        assert friendly_error_message(exc) == "Please try again later."

    def test_permission_error_passthrough(self):
        exc = PermissionError("Only counselors can schedule follow-up sessions.")
        assert friendly_error_message(exc) == "Only counselors can schedule follow-up sessions."

    def test_import_validation_passthrough(self):
        exc = ImportValidationError("File rejected — try another file.")
        assert friendly_error_message(exc) == "File rejected — try another file."

    def test_technical_embedding_error_hidden(self):
        exc = RuntimeError("Embedding API failed: [Errno 11001] getaddrinfo failed")
        message = friendly_error_message(exc, context="recommendation_generate")
        assert "Embedding" not in message
        assert "Errno" not in message
        assert "getaddrinfo" not in message
        assert "support draft" in message.lower()

    def test_generic_technical_error(self):
        exc = ValueError("Invalid LLM JSON: 3 validation errors for RecommendationPayload")
        message = friendly_error_message(exc, context="general")
        assert "validation" not in message.lower()
        assert "json" not in message.lower()

    def test_safe_value_error_passthrough(self):
        exc = ValueError("Only draft recommendations can be approved.")
        assert friendly_error_message(exc) == "Only draft recommendations can be approved."

    def test_permission_denied(self):
        exc = PermissionDenied("You do not have permission to access this resource.")
        assert friendly_error_message(exc) == "You do not have permission to access this resource."
