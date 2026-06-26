"""Scenario 2 — health follow-up, referrals, failure injection (Track B & D)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from cases.models import CaseEvent, CaseStatus
from cases.services import CaseService
from core.constants import Governorate
from governance.models import AuditLog
from health.models import FollowUpAppointment
from health.services import HealthService, ReferralService


def _make_case(teacher):
    return CaseService.create_case_from_intake(
        actor=teacher,
        pseudonym="Health-Student-01",
        age=15,
        governorate=Governorate.KASSERINE,
        school_name="Test School",
        attendance_rate=Decimal("58"),
        grade_trend="declining",
        missed_days_last_term=14,
        behavior_notes="withdrawn",
    )


@pytest.mark.django_db
class TestFollowUpWorkflow:
    def test_schedule_and_missed_reminder_logged(self, teacher, counselor):
        case = _make_case(teacher)
        CaseService.transition_status(
            case=case,
            actor=counselor,
            to_status=CaseStatus.IN_REVIEW,
        )

        past = timezone.now() - timedelta(days=2)
        appt = HealthService.schedule_appointment(
            case=case,
            actor=counselor,
            scheduled_at=past,
            session_notes="Initial counselling session",
            correlation_id="test-corr-001",
        )
        assert appt.case_id == case.pk

        HealthService.update_appointment_status(
            appointment=appt,
            actor=counselor,
            new_status=FollowUpAppointment.Status.MISSED,
            correlation_id="test-corr-002",
        )
        appt.refresh_from_db()
        assert appt.reminder_sent is True
        assert appt.reminder_sent_at is not None

        assert AuditLog.objects.filter(
            action="missed_session_reminder",
            target_id=case.case_code,
            result=AuditLog.Result.SUCCESS,
        ).exists()
        assert CaseEvent.objects.filter(
            case=case,
            event_type=CaseEvent.EventType.REMINDER,
        ).exists()

    def test_scan_missed_appointments(self, teacher, counselor):
        case = _make_case(teacher)
        HealthService.schedule_appointment(
            case=case,
            actor=counselor,
            scheduled_at=timezone.now() - timedelta(hours=3),
        )
        count = HealthService.scan_missed_appointments(actor=counselor)
        assert count == 1
        assert FollowUpAppointment.objects.filter(
            case=case,
            status=FollowUpAppointment.Status.MISSED,
            reminder_sent=True,
        ).exists()

    def test_referral_creates_timeline_event(self, teacher, counselor):
        case = _make_case(teacher)
        CaseService.transition_status(
            case=case,
            actor=counselor,
            to_status=CaseStatus.IN_REVIEW,
        )
        referral = ReferralService.create_referral(
            case=case,
            actor=counselor,
            to_sector="health",
            reason="Needs counselling support after missed sessions.",
        )
        assert referral.pk
        assert CaseEvent.objects.filter(
            case=case,
            event_type=CaseEvent.EventType.REFERRAL,
        ).exists()


@pytest.mark.django_db
class TestScenario2Security:
    def test_teacher_cannot_schedule_appointment(self, teacher, counselor):
        case = _make_case(teacher)
        with pytest.raises(PermissionError, match="Only counselors"):
            HealthService.schedule_appointment(
                case=case,
                actor=teacher,
                scheduled_at=timezone.now() + timedelta(days=1),
            )

    def test_teacher_blocked_from_follow_up_list(self, teacher):
        client = Client()
        client.force_login(teacher)
        response = client.get(reverse("health:follow_up_list"))
        assert response.status_code == 403
        assert AuditLog.objects.filter(
            action="unauthorized_access_attempt",
            result=AuditLog.Result.BLOCKED,
            actor=teacher,
        ).exists()

    def test_teacher_cannot_create_referral(self, teacher, counselor):
        case = _make_case(teacher)
        with pytest.raises(PermissionError, match="Only counselors"):
            ReferralService.create_referral(
                case=case,
                actor=teacher,
                to_sector="health",
                reason="Should be blocked",
            )


@pytest.mark.django_db
class TestScenario2FailureInjection:
    """Controlled failures with safe recovery (Track D evidence)."""

    def test_invalid_appointment_past_scan_is_idempotent(self, teacher, counselor):
        """Marking missed twice does not duplicate reminder audit storms."""
        case = _make_case(teacher)
        appt = HealthService.schedule_appointment(
            case=case,
            actor=counselor,
            scheduled_at=timezone.now() - timedelta(days=1),
        )
        HealthService.update_appointment_status(
            appointment=appt,
            actor=counselor,
            new_status=FollowUpAppointment.Status.MISSED,
        )
        before = AuditLog.objects.filter(action="missed_session_reminder").count()
        HealthService.update_appointment_status(
            appointment=appt,
            actor=counselor,
            new_status=FollowUpAppointment.Status.ATTENDED,
        )
        HealthService.update_appointment_status(
            appointment=appt,
            actor=counselor,
            new_status=FollowUpAppointment.Status.MISSED,
        )
        after = AuditLog.objects.filter(action="missed_session_reminder").count()
        assert after == before + 1

    def test_scan_skips_already_reminded(self, teacher, counselor):
        case = _make_case(teacher)
        appt = HealthService.schedule_appointment(
            case=case,
            actor=counselor,
            scheduled_at=timezone.now() - timedelta(hours=2),
        )
        HealthService.update_appointment_status(
            appointment=appt,
            actor=counselor,
            new_status=FollowUpAppointment.Status.MISSED,
        )
        assert HealthService.scan_missed_appointments(actor=counselor) == 0
