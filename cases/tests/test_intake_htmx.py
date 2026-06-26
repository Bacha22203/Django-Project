import pytest
from django.test import Client
from django.urls import reverse


@pytest.mark.django_db
class TestIntakeHtmx:
    def test_invalid_intake_returns_panel_with_alert(self, teacher):
        client = Client()
        client.force_login(teacher)
        url = reverse("cases:intake")
        response = client.post(
            url,
            {"pseudonym": "Real Name Here", "age": 14},
            HTTP_HX_REQUEST="true",
        )
        assert response.status_code == 200
        assert "intake-panel" in response.content.decode()
        assert "Please fix the errors below" in response.content.decode()

    def test_valid_intake_htmx_redirects_to_detail(self, teacher):
        client = Client()
        client.force_login(teacher)
        url = reverse("cases:intake")
        response = client.post(
            url,
            {
                "pseudonym": "STU-HTMX-001",
                "age": 15,
                "governorate": "kasserine",
                "school_name": "Test School",
                "attendance_rate": "75.00",
                "grade_trend": "stable",
                "missed_days_last_term": 3,
                "behavior_notes": "Generally engaged in class.",
            },
            HTTP_HX_REQUEST="true",
        )
        assert response.status_code == 200
        assert response["HX-Redirect"].startswith("/cases/")


@pytest.mark.django_db
class TestImportHtmx:
    def test_invalid_import_returns_panel_with_alert(self, teacher):
        client = Client()
        client.force_login(teacher)
        url = reverse("cases:import")
        response = client.post(
            url,
            {},
            HTTP_HX_REQUEST="true",
        )
        assert response.status_code == 200
        assert "import-panel" in response.content.decode()
        assert "Please choose a CSV file" in response.content.decode()
