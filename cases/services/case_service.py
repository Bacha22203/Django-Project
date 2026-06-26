"""Case lifecycle service layer (Track A)."""



from decimal import Decimal



from datetime import timedelta



from django.db import transaction

from django.utils import timezone



from accounts.models import User

from cases.models import (

    CaseEvent,

    CaseStatus,

    EducationSnapshot,

    Intervention,

    RiskPolicy,

    YouthCase,

)

from cases.services.risk_engine import assess_education_risk

from cases.state_machine import can_transition

from core.constants import UserRole

from governance.models import AuditLog

from governance.services import AuditService





class CaseService:

    @staticmethod

    def get_active_policy() -> RiskPolicy:

        policy = RiskPolicy.objects.filter(is_active=True).first()

        if not policy:

            policy = RiskPolicy.objects.create()

        return policy



    @staticmethod

    def _next_case_code(governorate: str) -> str:

        prefix = governorate[:3].upper()

        count = YouthCase.objects.filter(governorate=governorate).count() + 1

        return f"YTH-{prefix}-{count:04d}"



    # Create a new case from intake form or CSV row

    @staticmethod

    @transaction.atomic

    def create_case_from_intake(

        *,

        actor: User,

        pseudonym: str,

        age: int,

        governorate: str,

        school_name: str,

        attendance_rate: Decimal,

        grade_trend: str,

        missed_days_last_term: int,

        behavior_notes: str,

        support_sessions_count: int = 0,

        correlation_id: str | None = None,

    ) -> YouthCase:

        if not actor.is_teacher and not actor.is_platform_admin:

            raise PermissionError("Only Teachers or Platform Admin can record intake.")



        if actor.is_teacher and actor.governorate and governorate != actor.governorate:

            raise PermissionError(

                "You can only record cases in your assigned governorate "

                f"({actor.get_governorate_display()})."

            )



        policy = CaseService.get_active_policy()

        risk = assess_education_risk(

            attendance_rate=attendance_rate,

            grade_trend=grade_trend,

            missed_days_last_term=missed_days_last_term,

            behavior_notes=behavior_notes,

            policy=policy,

        )



        case = YouthCase.objects.create(

            case_code=CaseService._next_case_code(governorate),

            pseudonym=pseudonym,

            age=age,

            governorate=governorate,

            school_name=school_name,

            status=CaseStatus.NEW,

            risk_level=risk.level,

            risk_score=risk.score,

            risk_explanation=risk.explanation,

            created_by=actor,

        )



        EducationSnapshot.objects.create(

            case=case,

            attendance_rate=attendance_rate,

            grade_trend=grade_trend,

            missed_days_last_term=missed_days_last_term,

            behavior_notes=behavior_notes,

            support_sessions_count=support_sessions_count,

        )



        CaseEvent.objects.create(

            case=case,

            event_type=CaseEvent.EventType.INTAKE,

            description=f"Case intake recorded for {pseudonym}.",

            actor=actor,

            actor_role=actor.role,

        )

        CaseEvent.objects.create(

            case=case,

            event_type=CaseEvent.EventType.ASSESSMENT,

            description=risk.explanation,

            actor=actor,

            actor_role=actor.role,

            metadata={"risk_score": risk.score, "risk_level": risk.level, "factors": risk.factors},

        )



        AuditService.log(

            actor=actor,

            action="case_intake",

            target_type="case",

            target_id=case.case_code,

            result=AuditLog.Result.SUCCESS,

            detail={"risk_level": risk.level, "risk_score": risk.score},

            correlation_id=correlation_id,

        )

        return case



    # Move a case to a new workflow status

    @staticmethod

    @transaction.atomic

    def transition_status(

        *,

        case: YouthCase,

        actor: User,

        to_status: str,

        reason: str = "",

        correlation_id: str | None = None,

    ) -> YouthCase:

        ok, msg = can_transition(case.status, to_status, actor.role)

        if not ok:

            AuditService.log(

                actor=actor,

                action="case_transition_blocked",

                target_type="case",

                target_id=case.case_code,

                result=AuditLog.Result.BLOCKED,

                reason=msg,

                correlation_id=correlation_id,

            )

            raise PermissionError(msg)



        from_status = case.status

        case.status = to_status

        case.updated_at = timezone.now()

        if actor.is_counselor and not case.assigned_counselor:

            case.assigned_counselor = actor

        case.save(update_fields=["status", "updated_at", "assigned_counselor"])



        CaseEvent.objects.create(

            case=case,

            event_type=CaseEvent.EventType.STATUS_CHANGE,

            description=f"Status changed from {from_status} to {to_status}. {reason}".strip(),

            actor=actor,

            actor_role=actor.role,

            metadata={"from": from_status, "to": to_status},

        )



        AuditService.log(

            actor=actor,

            action="case_transition",

            target_type="case",

            target_id=case.case_code,

            result=AuditLog.Result.SUCCESS,

            detail={"from": from_status, "to": to_status},

            correlation_id=correlation_id,

        )

        return case



    # Record a support plan on a case

    @staticmethod

    @transaction.atomic

    def add_intervention(

        *,

        case: YouthCase,

        actor: User,

        title: str,

        explanation: str,

        priority_order: int = 1,

        correlation_id: str | None = None,

    ) -> Intervention:

        if not actor.is_counselor and not actor.is_platform_admin:

            raise PermissionError("Only Counselors can add interventions.")



        intervention = Intervention.objects.create(

            case=case,

            title=title,

            explanation=explanation,

            priority_order=priority_order,

            created_by=actor,

        )



        CaseEvent.objects.create(

            case=case,

            event_type=CaseEvent.EventType.INTERVENTION,

            description=f"Intervention: {title}",

            actor=actor,

            actor_role=actor.role,

            metadata={"explanation": explanation},

        )



        if case.status == CaseStatus.IN_REVIEW:

            CaseService.transition_status(

                case=case,

                actor=actor,

                to_status=CaseStatus.INTERVENTION,

                reason="Intervention plan started.",

                correlation_id=correlation_id,

            )



        return intervention



    # Cases the current user is allowed to see

    @staticmethod

    def cases_for_user(user: User):

        """Role-scoped queryset with ORM optimization (Track A)."""

        qs = YouthCase.objects.select_related(

            "created_by",

            "assigned_counselor",

            "education",

        ).prefetch_related("events", "interventions")



        if user.is_teacher:

            if user.governorate:

                qs = qs.filter(governorate=user.governorate)

            else:

                qs = qs.filter(created_by=user)

        elif user.is_counselor and user.governorate:

            qs = qs.filter(governorate=user.governorate)

        return qs



    # Lightweight queryset for CSV export

    @staticmethod

    def cases_for_export(user: User):

        """Lean queryset for CSV export (no prefetch — safe for .iterator())."""

        qs = YouthCase.objects.all()

        if user.is_teacher:

            if user.governorate:

                qs = qs.filter(governorate=user.governorate)

            else:

                qs = qs.filter(created_by=user)

        elif user.is_counselor and user.governorate:

            qs = qs.filter(governorate=user.governorate)

        return qs.order_by("-created_at")



    # Summary numbers for the dashboard

    @staticmethod

    def dashboard_metrics(user: User | None = None):

        from django.db.models import Count



        qs = CaseService.cases_for_user(user) if user and user.is_authenticated else YouthCase.objects.all()

        total = qs.count()

        by_status = dict(

            qs.values("status").annotate(c=Count("id")).values_list("status", "c")

        )

        high_risk = qs.filter(risk_level="high").count()

        completed = qs.filter(

            status__in=[CaseStatus.FOLLOW_UP, CaseStatus.CLOSED]

        ).count()

        completion_rate = round((completed / total) * 100, 1) if total else 0.0



        scoped = bool(

            user

            and user.governorate

            and user.role in (UserRole.TEACHER, UserRole.COUNSELOR)

        )

        return {

            "total_cases": total,

            "high_risk_cases": high_risk,

            "workflow_completion_rate": completion_rate,

            "cases_by_status": by_status,

            "open_cases": total - by_status.get(CaseStatus.CLOSED, 0),

            "scoped": scoped,

            "scope_label": (

                user.get_governorate_display()

                if scoped

                else ""

            ),

        }



    # Recent counselor actions in the teacher's region

    @staticmethod

    def teacher_region_updates(user: User, *, limit: int = 8):

        """Recent counselor/admin actions on cases in the teacher's governorate."""

        if not user.is_teacher or not user.governorate:

            return []



        counselor_types = {

            CaseEvent.EventType.STATUS_CHANGE,

            CaseEvent.EventType.INTERVENTION,

            CaseEvent.EventType.REFERRAL,

            CaseEvent.EventType.HEALTH_SESSION,

            CaseEvent.EventType.NOTE,

        }

        since = timezone.now() - timedelta(days=14)

        return list(

            CaseEvent.objects.filter(

                case__governorate=user.governorate,

                event_type__in=counselor_types,

                created_at__gte=since,

            )

            .exclude(actor=user)

            .filter(actor_role__in=[UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN])

            .select_related("case", "actor")

            .order_by("-created_at")[:limit]

        )



    # Cases in the teacher's region that a counselor has picked up

    @staticmethod

    def teacher_progress_snapshot(user: User, *, limit: int = 6):

        """Cases in the teacher's region that moved beyond 'new' (counselor engaged)."""

        if not user.is_teacher or not user.governorate:

            return []



        return list(

            YouthCase.objects.filter(governorate=user.governorate)

            .exclude(status=CaseStatus.NEW)

            .exclude(status=CaseStatus.CLOSED)

            .select_related("assigned_counselor")

            .order_by("-updated_at")[:limit]

        )

