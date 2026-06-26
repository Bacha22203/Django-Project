import pytest
from decimal import Decimal

from accounts.models import User
from accounts.services import AccountService
from core.constants import Governorate, UserRole


# Shared test client for API calls
@pytest.fixture
def api_client():
    from rest_framework.test import APIClient

    return APIClient()


# Admin user for creating other test users
@pytest.fixture
def admin(db):
    return User.objects.create_superuser(
        email="admin@test.tn",
        password="AdminPass12345!",
    )


# Teacher user in Kasserine governorate
@pytest.fixture
def teacher(db, admin):
    return AccountService.provision_user(
        created_by=admin,
        email="teacher@test.tn",
        password="TeacherPass12345!",
        role=UserRole.TEACHER,
        governorate=Governorate.KASSERINE,
    )


# Counselor user in Sidi Bouzid governorate
@pytest.fixture
def counselor(db, admin):
    return AccountService.provision_user(
        created_by=admin,
        email="counselor@test.tn",
        password="CounselorPass12345!",
        role=UserRole.COUNSELOR,
        governorate=Governorate.SIDI_BOUZID,
    )
