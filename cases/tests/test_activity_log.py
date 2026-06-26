"""Tests for activity log search."""

import pytest
from django.test import Client
from django.urls import reverse

from cases.models import CaseEvent, CaseStatus
from cases.services import CaseService
from core.constants import Governorate, UserRole


@pytest.mark.django_db
class TestActivityLog:
    def test_counselor_sees_events(self, teacher, counselor):
        case = CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="ACT-01",
            age=14,
            governorate=Governorate.KASSERINE,
            school_name="School",
            attendance_rate=60,
            grade_trend="declining",
            missed_days_last_term=10,
            behavior_notes="",
        )
        CaseService.transition_status(
            case=case,
            actor=counselor,
            to_status=CaseStatus.IN_REVIEW,
        )
        client = Client()
        client.force_login(counselor)
        response = client.get(reverse("cases:activity"))
        assert response.status_code == 200
        assert CaseEvent.objects.filter(case=case).exists()

    def test_filter_by_case_code(self, teacher, counselor):
        case = CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="ACT-02",
            age=14,
            governorate=Governorate.KASSERINE,
            school_name="School",
            attendance_rate=80,
            grade_trend="stable",
            missed_days_last_term=2,
            behavior_notes="",
        )
        client = Client()
        client.force_login(counselor)
        response = client.get(
            reverse("cases:activity"),
            {"case_code": case.case_code},
        )
        assert response.status_code == 200
        assert case.case_code.encode() in response.content
