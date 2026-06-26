"""Alert threshold configuration — counselor (supervisor) only."""

import pytest
from django.urls import reverse


@pytest.mark.django_db
class TestRiskPolicyAccess:
    def test_counselor_can_access(self, counselor, client):
        client.force_login(counselor)
        response = client.get(reverse("cases:risk_policy"))
        assert response.status_code == 200

    def test_admin_denied(self, admin, client):
        client.force_login(admin)
        response = client.get(reverse("cases:risk_policy"))
        assert response.status_code == 403

    def test_teacher_denied(self, teacher, client):
        client.force_login(teacher)
        response = client.get(reverse("cases:risk_policy"))
        assert response.status_code == 403
