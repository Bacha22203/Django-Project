"""PDF export endpoints — role-scoped reports."""

import pytest
from django.urls import reverse

from cases.models import YouthCase
from core.constants import Governorate


@pytest.mark.django_db
class TestPdfExports:
    def test_teacher_can_download_cases_pdf(self, teacher, client):
        client.force_login(teacher)
        response = client.get(reverse("cases:export_pdf"))
        assert response.status_code == 200
        assert response["Content-Type"] == "application/pdf"
        assert response.content[:4] == b"%PDF"

    def test_counselor_can_download_cases_pdf(self, counselor, client):
        client.force_login(counselor)
        response = client.get(reverse("cases:export_pdf"))
        assert response.status_code == 200
        assert response.content[:4] == b"%PDF"

    def test_admin_platform_pdf(self, admin, client):
        client.force_login(admin)
        response = client.get(reverse("core:export_platform_pdf"))
        assert response.status_code == 200
        assert response.content[:4] == b"%PDF"

    def test_counselor_denied_platform_pdf(self, counselor, client):
        client.force_login(counselor)
        response = client.get(reverse("core:export_platform_pdf"))
        assert response.status_code == 403

    def test_case_detail_pdf(self, teacher, client):
        case = YouthCase.objects.filter(governorate=teacher.governorate).first()
        if not case:
            pytest.skip("No case in teacher governorate")
        client.force_login(teacher)
        response = client.get(reverse("cases:export_case_pdf", args=[case.case_code]))
        assert response.status_code == 200
        assert response.content[:4] == b"%PDF"
