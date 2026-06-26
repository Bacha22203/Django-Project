"""Tests for platform insights view."""

import pytest
from django.urls import reverse


@pytest.mark.django_db
class TestInsightsView:
    def test_platform_admin_can_access(self, admin, client):
        client.force_login(admin)
        response = client.get(reverse("core:insights"))
        assert response.status_code == 200
        assert b"National Youth Support Insights" in response.content

    def test_teacher_denied(self, teacher, client):
        client.force_login(teacher)
        response = client.get(reverse("core:insights"))
        assert response.status_code == 403

    def test_counselor_denied(self, counselor, client):
        client.force_login(counselor)
        response = client.get(reverse("core:insights"))
        assert response.status_code == 403
