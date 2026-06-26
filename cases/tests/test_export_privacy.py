"""Track B — export redaction tests."""

from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse

from cases.services import CaseService
from core.constants import Governorate


@pytest.mark.django_db
class TestExportRedaction:
    def test_teacher_export_masks_pseudonym(self, teacher):
        CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="Synth-Student-99",
            age=14,
            governorate=Governorate.KASSERINE,
            school_name="School",
            attendance_rate=Decimal("70"),
            grade_trend="stable",
            missed_days_last_term=3,
            behavior_notes="",
        )
        client = Client()
        client.force_login(teacher)
        response = client.get(reverse("cases:export"))
        assert response.status_code == 200
        body = response.content.decode("utf-8")
        assert "Synt****" in body
        assert "Synth-Student-99" not in body

    def test_counselor_export_shows_full_pseudonym(self, teacher, counselor):
        CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="Synth-Student-99",
            age=14,
            governorate=Governorate.KASSERINE,
            school_name="School",
            attendance_rate=Decimal("70"),
            grade_trend="stable",
            missed_days_last_term=3,
            behavior_notes="",
        )
        client = Client()
        client.force_login(counselor)
        response = client.get(reverse("cases:export"))
        body = response.content.decode("utf-8")
        assert "Synth-Student-99" in body
