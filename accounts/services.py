"""Account service layer — provisioning and auth business logic (Track A)."""

import logging

from django.contrib.auth import authenticate
from django.db import transaction

from accounts.models import User
from core.constants import UserRole
from governance.services import AuditService

logger = logging.getLogger("hope_youth")


# Business logic for creating accounts and checking login credentials.
class AccountService:
    """User lifecycle operations with audit trails."""

    # Create a teacher or counselor account (platform admin only).
    @staticmethod
    @transaction.atomic
    def provision_user(
        *,
        created_by: User,
        email: str,
        password: str,
        role: str,
        first_name: str = "",
        last_name: str = "",
        governorate: str = "",
        organization_name: str = "",
        correlation_id: str | None = None,
    ) -> User:
        """
        Create a Teacher or Counselor account (Platform Admin only).

        Raises PermissionError if caller is not Platform Admin.
        Raises ValueError for invalid role or missing governorate for Teachers.
        """
        # Only platform admins may create new accounts.
        if not created_by.is_platform_admin:
            raise PermissionError("Only Platform Admin can provision accounts.")

        # Reject invalid roles and missing region for teachers/counselors.
        if role == UserRole.PLATFORM_ADMIN:
            raise ValueError(
                "Platform Admin accounts cannot be created through provisioning."
            )

        if role not in (UserRole.TEACHER, UserRole.COUNSELOR):
            raise ValueError(f"Invalid role for provisioning: {role}")

        if role in (UserRole.TEACHER, UserRole.COUNSELOR) and not governorate:
            raise ValueError(f"Governorate is required for {role} accounts.")

        if User.objects.filter(email__iexact=email).exists():
            raise ValueError("An account with this email already exists.")

        # Save the new user and write an audit log entry.
        user = User.objects.create_user(
            email=email,
            password=password,
            role=role,
            first_name=first_name,
            last_name=last_name,
            governorate=governorate,
            organization_name=organization_name,
            is_active=True,
        )

        AuditService.log(
            actor=created_by,
            action="user_provisioned",
            target_type="user",
            target_id=str(user.pk),
            result="success",
            detail={
                "provisioned_role": role,
                "provisioned_email": email,
            },
            correlation_id=correlation_id,
        )

        logger.info(
            "User provisioned",
            extra={
                "correlation_id": correlation_id,
                "user_id": created_by.pk,
                "user_role": created_by.role,
                "action": "user_provisioned",
                "result": "success",
            },
        )
        return user

    # Check email and password; returns the user or None.
    @staticmethod
    def authenticate_user(*, email: str, password: str, request=None):
        """Authenticate by email; returns user or None."""
        return authenticate(request=request, username=email, password=password)
