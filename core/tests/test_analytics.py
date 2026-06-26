"""Tests for platform analytics service."""

import pytest
from decimal import Decimal

from cases.models import YouthCase
from cases.services import CaseService
from core.analytics_service import build_platform_insights
from core.constants import Governorate


@pytest.mark.django_db
class TestPlatformInsights:
    def test_returns_kpis_matching_database(self, teacher, admin):
        CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="INS-001",
            age=14,
            governorate=Governorate.KASSERINE,
            school_name="School A",
            attendance_rate=Decimal("55"),
            grade_trend="declining",
            missed_days_last_term=15,
            behavior_notes="absent",
        )
        insights = build_platform_insights()
        assert insights["kpis"]["total_cases"] == YouthCase.objects.count()
        assert insights["kpis"]["total_cases"] >= 1
        assert "workflow_funnel" in insights
        assert len(insights["workflow_funnel"]) == 6

    def test_governorate_breakdown_has_labels(self, teacher):
        CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="INS-002",
            age=15,
            governorate=Governorate.KASSERINE,
            school_name="School B",
            attendance_rate=Decimal("80"),
            grade_trend="stable",
            missed_days_last_term=3,
            behavior_notes="",
        )
        insights = build_platform_insights()
        kasserine = next(
            (g for g in insights["governorate_breakdown"] if g["code"] == Governorate.KASSERINE),
            None,
        )
        assert kasserine is not None
        assert kasserine["label"] == "Kasserine"
        assert kasserine["total"] >= 1
        assert "image" in kasserine
        assert kasserine["share_pct"] <= 100

    def test_risk_distribution_sums_to_total(self, teacher):
        CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="INS-003",
            age=16,
            governorate=Governorate.KASSERINE,
            school_name="School C",
            attendance_rate=Decimal("50"),
            grade_trend="declining",
            missed_days_last_term=20,
            behavior_notes="",
        )
        insights = build_platform_insights()
        risk_sum = sum(r["count"] for r in insights["risk_distribution"])
        assert risk_sum == insights["kpis"]["total_cases"]
