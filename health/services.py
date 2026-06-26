"""Health and referral business logic (Track A)."""

from django.db import transaction
from django.utils import timezone

from accounts.models import User
from cases.models import CaseEvent, CaseStatus, YouthCase
from cases.services.case_service import CaseService
from cases.state_machine import can_transition
from governance.models import AuditLog
from governance.services import AuditService
from health.models import CrossSectorReferral, FollowUpAppointment


# Follow-up sessions: schedule, update, and missed-session handling
class HealthService:
    @staticmethod
    @transaction.atomic
    def schedule_appointment(
        *,
        case: YouthCase,
        actor: User,
        scheduled_at,
        session_notes: str = "",
        correlation_id: str | None = None,
    ) -> FollowUpAppointment:
        # Only counselors and admins can book sessions
        if not actor.is_counselor and not actor.is_platform_admin:
            raise PermissionError("Only counselors can schedule follow-up sessions.")

        appt = FollowUpAppointment.objects.create(
            case=case,
            scheduled_at=scheduled_at,
            session_notes=session_notes,
            created_by=actor,
        )

        CaseEvent.objects.create(
            case=case,
            event_type=CaseEvent.EventType.HEALTH_SESSION,
            description=f"Follow-up session scheduled for {scheduled_at:%d %b %Y at %H:%M}.",
            actor=actor,
            actor_role=actor.role,
        )

        # Move case to follow-up when a session is booked
        if case.status in (CaseStatus.IN_REVIEW, CaseStatus.INTERVENTION):
            CaseService.transition_status(
                case=case,
                actor=actor,
                to_status=CaseStatus.FOLLOW_UP,
                reason="Health follow-up scheduled.",
                correlation_id=correlation_id,
            )

        AuditService.log(
            actor=actor,
            action="appointment_scheduled",
            target_type="case",
            target_id=case.case_code,
            result=AuditLog.Result.SUCCESS,
            correlation_id=correlation_id,
        )
        return appt

    @staticmethod
    @transaction.atomic
    def update_appointment_status(
        *,
        appointment: FollowUpAppointment,
        actor: User,
        new_status: str,
        wellbeing_score: int | None = None,
        correlation_id: str | None = None,
    ) -> FollowUpAppointment:
        if not actor.is_counselor and not actor.is_platform_admin:
            raise PermissionError("Only counselors can update session status.")

        appointment.status = new_status
        if wellbeing_score is not None:
            appointment.wellbeing_score = wellbeing_score
        appointment.save()

        # Send reminder when a session is marked missed
        if new_status == FollowUpAppointment.Status.MISSED:
            HealthService._send_missed_reminder(appointment, actor, correlation_id)

        CaseEvent.objects.create(
            case=appointment.case,
            event_type=CaseEvent.EventType.HEALTH_SESSION,
            description=f"Session marked as {appointment.get_status_display()}.",
            actor=actor,
            actor_role=actor.role,
            metadata={"appointment_id": appointment.pk, "status": new_status},
        )
        return appointment

    @staticmethod
    def _send_missed_reminder(
        appointment: FollowUpAppointment,
        actor: User,
        correlation_id: str | None,
    ):
        """Log reminder/referral action for missed follow-up (Scenario 2 requirement)."""
        appointment.reminder_sent = True
        appointment.reminder_sent_at = timezone.now()
        appointment.save(update_fields=["reminder_sent", "reminder_sent_at"])

        CaseEvent.objects.create(
            case=appointment.case,
            event_type=CaseEvent.EventType.REMINDER,
            description=(
                f"Reminder sent: missed follow-up on {appointment.scheduled_at:%d %b %Y}. "
                "Counselor notified for re-engagement."
            ),
            actor=actor,
            actor_role=actor.role,
        )

        AuditService.log(
            actor=actor,
            action="missed_session_reminder",
            target_type="case",
            target_id=appointment.case.case_code,
            result=AuditLog.Result.SUCCESS,
            detail={"appointment_id": appointment.pk},
            correlation_id=correlation_id,
        )

    @staticmethod
    def scan_missed_appointments(*, actor: User, correlation_id: str | None = None) -> int:
        """Detect overdue scheduled sessions and trigger reminders."""
        overdue = FollowUpAppointment.objects.filter(
            status=FollowUpAppointment.Status.SCHEDULED,
            scheduled_at__lt=timezone.now(),
            reminder_sent=False,
        ).select_related("case")

        count = 0
        for appt in overdue:
            HealthService.update_appointment_status(
                appointment=appt,
                actor=actor,
                new_status=FollowUpAppointment.Status.MISSED,
                correlation_id=correlation_id,
            )
            count += 1
        return count

    @staticmethod
    def dashboard_stats(user: User | None = None):
        # Counts for dashboard widgets (scoped by region for counselors)
        appt_qs = FollowUpAppointment.objects.all()
        ref_qs = CrossSectorReferral.objects.all()
        if user and user.is_counselor and user.governorate:
            appt_qs = appt_qs.filter(case__governorate=user.governorate)
            ref_qs = ref_qs.filter(case__governorate=user.governorate)

        missed = appt_qs.filter(status=FollowUpAppointment.Status.MISSED).count()
        upcoming = appt_qs.filter(
            status=FollowUpAppointment.Status.SCHEDULED,
            scheduled_at__gte=timezone.now(),
        ).count()
        pending_referrals = ref_qs.filter(
            status=CrossSectorReferral.Status.PENDING
        ).count()
        return {
            "missed_sessions": missed,
            "upcoming_sessions": upcoming,
            "pending_referrals": pending_referrals,
        }


# Cross-sector referrals between school and other services
class ReferralService:
    @staticmethod
    @transaction.atomic
    def create_referral(
        *,
        case: YouthCase,
        actor: User,
        to_sector: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> CrossSectorReferral:
        if not actor.is_counselor and not actor.is_platform_admin:
            raise PermissionError("Only counselors can create cross-sector referrals.")

        referral = CrossSectorReferral.objects.create(
            case=case,
            to_sector=to_sector,
            reason=reason,
            created_by=actor,
        )

        # Update case status when referral is allowed
        ok, msg = can_transition(case.status, CaseStatus.REFERRAL, actor.role)
        if ok:
            CaseService.transition_status(
                case=case,
                actor=actor,
                to_status=CaseStatus.REFERRAL,
                reason=f"Referral to {referral.get_to_sector_display()}.",
                correlation_id=correlation_id,
            )

        CaseEvent.objects.create(
            case=case,
            event_type=CaseEvent.EventType.REFERRAL,
            description=f"Referral to {referral.get_to_sector_display()}: {reason}",
            actor=actor,
            actor_role=actor.role,
        )

        AuditService.log(
            actor=actor,
            action="cross_sector_referral",
            target_type="case",
            target_id=case.case_code,
            result=AuditLog.Result.SUCCESS,
            detail={"to_sector": to_sector},
            correlation_id=correlation_id,
        )
        return referral

    @staticmethod
    @transaction.atomic
    def accept_referral(
        *,
        referral: CrossSectorReferral,
        actor: User,
        correlation_id: str | None = None,
    ) -> CrossSectorReferral:
        if not actor.is_counselor and not actor.is_platform_admin:
            raise PermissionError("Only counselors can accept referrals.")

        referral.status = CrossSectorReferral.Status.ACCEPTED
        referral.accepted_by = actor
        referral.save()

        CaseEvent.objects.create(
            case=referral.case,
            event_type=CaseEvent.EventType.REFERRAL,
            description=f"Referral accepted by {actor.email}.",
            actor=actor,
            actor_role=actor.role,
        )
        return referral
