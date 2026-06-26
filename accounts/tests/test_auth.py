import pytest
from django.urls import reverse

from accounts.models import User
from accounts.services import AccountService
from core.constants import Governorate, UserRole
from governance.models import AuditLog


@pytest.fixture
def platform_admin(db):
    return User.objects.create_user(
        email="admin@hopebridge.tn",
        password="SecurePass123!",
        role=UserRole.PLATFORM_ADMIN,
        is_staff=True,
    )


@pytest.fixture
def teacher(db, platform_admin):
    return AccountService.provision_user(
        created_by=platform_admin,
        email="teacher@school.tn",
        password="TeacherPass123!",
        role=UserRole.TEACHER,
        governorate=Governorate.KASSERINE,
        organization_name="Lycée Kasserine",
    )


@pytest.mark.django_db
class TestAuthentication:
    def test_login_success(self, client, teacher):
        response = client.post(
            reverse("accounts:login"),
            {"username": teacher.email, "password": "TeacherPass123!"},
        )
        assert response.status_code == 302
        assert AuditLog.objects.filter(action="login", result="success").exists()

    def test_login_failure_audited(self, client, teacher):
        client.post(
            reverse("accounts:login"),
            {"username": teacher.email, "password": "wrong-password"},
        )
        assert AuditLog.objects.filter(action="login", result="failure").exists()

    def test_public_signup_blocked(self, client):
        response = client.get(reverse("accounts:register_blocked"))
        assert response.status_code == 302
        assert AuditLog.objects.filter(action="public_signup_blocked").exists()


@pytest.mark.django_db
class TestProvisioning:
    def test_admin_can_provision_teacher(self, platform_admin):
        user = AccountService.provision_user(
            created_by=platform_admin,
            email="newteacher@school.tn",
            password="NewTeacher123!",
            role=UserRole.TEACHER,
            governorate=Governorate.KAIROUAN,
        )
        assert user.role == UserRole.TEACHER
        assert user.governorate == Governorate.KAIROUAN

    def test_teacher_requires_governorate(self, platform_admin):
        with pytest.raises(ValueError, match="Governorate"):
            AccountService.provision_user(
                created_by=platform_admin,
                email="bad@school.tn",
                password="NewTeacher123!",
                role=UserRole.TEACHER,
            )

    def test_duplicate_email_rejected(self, platform_admin, teacher):
        with pytest.raises(ValueError, match="already exists"):
            AccountService.provision_user(
                created_by=platform_admin,
                email=teacher.email,
                password="AnotherPass123!",
                role=UserRole.TEACHER,
                governorate=Governorate.KASSERINE,
            )

    def test_counselor_requires_governorate(self, platform_admin):
        with pytest.raises(ValueError, match="Governorate"):
            AccountService.provision_user(
                created_by=platform_admin,
                email="nocounselor@school.tn",
                password="CounselorPass123!",
                role=UserRole.COUNSELOR,
            )

    def test_teacher_cannot_provision(self, platform_admin, teacher):
        with pytest.raises(PermissionError):
            AccountService.provision_user(
                created_by=teacher,
                email="hacker@evil.tn",
                password="HackerPass123!",
                role=UserRole.COUNSELOR,
            )

    def test_cannot_provision_platform_admin(self, platform_admin):
        with pytest.raises(ValueError, match="Platform Admin"):
            AccountService.provision_user(
                created_by=platform_admin,
                email="fakeadmin@evil.tn",
                password="FakeAdmin123!",
                role=UserRole.PLATFORM_ADMIN,
            )


@pytest.mark.django_db
class TestHealthEndpoint:
    def test_health_returns_json(self, client):
        response = client.get(reverse("core:health"))
        assert response.status_code in (200, 503)
        data = response.json()
        assert "status" in data
        assert response.get("X-Correlation-ID")
