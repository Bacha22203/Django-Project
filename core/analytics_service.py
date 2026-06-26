"""Platform analytics — all metrics derived from live database aggregates."""

from datetime import timedelta

from django.db.models import Avg, Count, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone

from accounts.models import User
from cases.models import CaseEvent, CaseStatus, EducationSnapshot, YouthCase
from core.constants import Governorate, UserRole
from core.governorate_visuals import get_governorate_label, get_governorate_visual
from governance.models import AuditLog
from health.models import CrossSectorReferral, FollowUpAppointment
from recommendations.models import InterventionRecommendation


# Simple percentage helper for dashboard numbers
def _pct(part: int, whole: int) -> float:
    if not whole:
        return 0.0
    return round((part / whole) * 100, 1)


def build_platform_insights() -> dict:
    """Full payload for the admin insights dashboard."""
    # Base case counts
    now = timezone.now()
    thirty_days_ago = now - timedelta(days=30)

    cases = YouthCase.objects.all()
    total_cases = cases.count()
    open_cases = cases.exclude(status=CaseStatus.CLOSED).count()
    closed_cases = cases.filter(status=CaseStatus.CLOSED).count()
    high_risk = cases.filter(risk_level="high").count()
    medium_risk = cases.filter(risk_level="medium").count()
    low_risk = cases.filter(risk_level="low").count()

    # —— Workflow funnel (logical order) ——
    status_order = [
        CaseStatus.NEW,
        CaseStatus.IN_REVIEW,
        CaseStatus.INTERVENTION,
        CaseStatus.REFERRAL,
        CaseStatus.FOLLOW_UP,
        CaseStatus.CLOSED,
    ]
    status_counts_raw = dict(
        cases.values("status").annotate(c=Count("id")).values_list("status", "c")
    )
    workflow_funnel = [
        {
            "status": code,
            "label": dict(CaseStatus.choices).get(code, code),
            "count": status_counts_raw.get(code, 0),
        }
        for code in status_order
    ]

    # —— Risk distribution ——
    risk_distribution = [
        {"level": "high", "label": "High concern", "count": high_risk, "color": "#b42318"},
        {"level": "medium", "label": "Moderate concern", "count": medium_risk, "color": "#e8a317"},
        {"level": "low", "label": "Low concern", "count": low_risk, "color": "#067647"},
    ]

    # —— By governorate (top regions with cases) ——
    gov_rows = (
        cases.values("governorate")
        .annotate(
            total=Count("id"),
            high=Count("id", filter=Q(risk_level="high")),
            open=Count("id", filter=~Q(status=CaseStatus.CLOSED)),
            avg_score=Avg("risk_score"),
        )
        .order_by("-total")
    )
    governorate_breakdown = []
    for row in gov_rows:
        code = row["governorate"]
        visual = get_governorate_visual(code)
        total = row["total"]
        governorate_breakdown.append(
            {
                "code": code,
                "label": get_governorate_label(code),
                "total": total,
                "high_risk": row["high"],
                "open": row["open"],
                "avg_risk_score": round(float(row["avg_score"] or 0), 1),
                "high_risk_pct": _pct(row["high"], total),
                "share_pct": _pct(total, total_cases),
                "image": visual["image"],
                "tagline": visual["tagline"],
            }
        )

    # —— Monthly intakes (last 12 months) ——
    twelve_months_ago = now - timedelta(days=365)
    monthly = (
        cases.filter(created_at__gte=twelve_months_ago)
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(count=Count("id"))
        .order_by("month")
    )
    intake_timeline = [
        {"month": row["month"].strftime("%b %Y"), "count": row["count"]}
        for row in monthly
        if row["month"]
    ]

    # —— Education signals (platform averages) ——
    edu_agg = EducationSnapshot.objects.aggregate(
        avg_attendance=Avg("attendance_rate"),
        avg_missed_days=Avg("missed_days_last_term"),
    )
    declining = EducationSnapshot.objects.filter(grade_trend="declining").count()
    edu_total = EducationSnapshot.objects.count()
    avg_attendance = round(float(edu_agg["avg_attendance"] or 0), 1)
    avg_missed = round(float(edu_agg["avg_missed_days"] or 0), 1)

    attendance_by_gov = (
        EducationSnapshot.objects.select_related("case")
        .values("case__governorate")
        .annotate(avg_attendance=Avg("attendance_rate"))
        .order_by("avg_attendance")
    )
    attendance_chart = [
        {
            "label": get_governorate_label(row["case__governorate"]),
            "value": round(float(row["avg_attendance"] or 0), 1),
        }
        for row in attendance_by_gov
    ]

    # —— Staff & activity ——
    staff = {
        "teachers": User.objects.filter(role=UserRole.TEACHER, is_active=True).count(),
        "counselors": User.objects.filter(role=UserRole.COUNSELOR, is_active=True).count(),
        "admins": User.objects.filter(role=UserRole.PLATFORM_ADMIN, is_active=True).count(),
    }

    events_30d = CaseEvent.objects.filter(created_at__gte=thirty_days_ago)
    activity_by_type = list(
        events_30d.values("event_type")
        .annotate(count=Count("id"))
        .order_by("-count")[:8]
    )
    for item in activity_by_type:
        item["label"] = dict(CaseEvent.EventType.choices).get(
            item["event_type"], item["event_type"]
        )

    # —— Health & referrals ——
    health_stats = {
        "missed_sessions": FollowUpAppointment.objects.filter(
            status=FollowUpAppointment.Status.MISSED
        ).count(),
        "upcoming": FollowUpAppointment.objects.filter(
            status=FollowUpAppointment.Status.SCHEDULED,
            scheduled_at__gte=now,
        ).count(),
        "pending_referrals": CrossSectorReferral.objects.filter(
            status=CrossSectorReferral.Status.PENDING
        ).count(),
    }

    # —— AI recommendations ——
    ai_total = InterventionRecommendation.objects.count()
    ai_approved = InterventionRecommendation.objects.filter(
        status=InterventionRecommendation.Status.APPROVED
    ).count()
    ai_rejected = InterventionRecommendation.objects.filter(
        status=InterventionRecommendation.Status.REJECTED
    ).count()
    ai_draft = InterventionRecommendation.objects.filter(
        status=InterventionRecommendation.Status.DRAFT
    ).count()
    ai_llm = InterventionRecommendation.objects.filter(
        source=InterventionRecommendation.Source.LLM
    ).count()

    # —— Governance (last 30 days) ——
    audit_30d = AuditLog.objects.filter(timestamp__gte=thirty_days_ago)
    audit_summary = {
        "total_events": audit_30d.count(),
        "logins": audit_30d.filter(action="login", result=AuditLog.Result.SUCCESS).count(),
        "failures": audit_30d.filter(result=AuditLog.Result.FAILURE).count(),
        "blocked": audit_30d.filter(result=AuditLog.Result.BLOCKED).count(),
    }

    # —— Completion rate (cases that reached follow-up or closed) ——
    progressed = cases.filter(
        status__in=[CaseStatus.FOLLOW_UP, CaseStatus.CLOSED]
    ).count()

    return {
        "generated_at": now.isoformat(),
        "kpis": {
            "total_cases": total_cases,
            "open_cases": open_cases,
            "closed_cases": closed_cases,
            "high_risk_cases": high_risk,
            "high_risk_pct": _pct(high_risk, total_cases),
            "completion_rate": _pct(progressed, total_cases),
            "new_last_30_days": cases.filter(created_at__gte=thirty_days_ago).count(),
            "avg_attendance": avg_attendance,
            "avg_missed_days": avg_missed,
            "declining_grades_pct": _pct(declining, edu_total),
        },
        "workflow_funnel": workflow_funnel,
        "risk_distribution": risk_distribution,
        "governorate_breakdown": governorate_breakdown,
        "intake_timeline": intake_timeline,
        "attendance_by_governorate": attendance_chart,
        "staff": staff,
        "activity_by_type": activity_by_type,
        "health_stats": health_stats,
        "ai_stats": {
            "total": ai_total,
            "approved": ai_approved,
            "rejected": ai_rejected,
            "draft": ai_draft,
            "llm_generated": ai_llm,
            "approval_rate": _pct(ai_approved, ai_approved + ai_rejected) if (ai_approved + ai_rejected) else 0,
        },
        "audit_summary": audit_summary,
    }
