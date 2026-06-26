"""Core views: dashboard shell, health endpoint, and friendly error pages."""

# Imports for auth, DB check, PDF, and dashboard data
import logging

from django.contrib.auth.decorators import login_required
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from accounts.decorators import role_required
from cases.services import CaseService
from core.analytics_service import build_platform_insights
from core.constants import UserRole
from core.governorate_visuals import SCHOOL_HERO, get_counselor_hero, prepare_regional_visual
from core.pdf_reports import build_platform_report_pdf
from core.user_messages import GENERIC_FAILURE, PERMISSION_DENIED, friendly_error_message
from health.services import HealthService

logger = logging.getLogger("hope_youth")


# Pick a short name for the dashboard greeting
def _greeting_name(user) -> str:
    """First name or display name for dashboard welcome."""
    if user.first_name:
        return user.first_name.strip()
    profile = getattr(user, "profile", None)
    if profile and profile.display_name:
        return profile.display_name.split()[0]
    return user.get_short_label()


@login_required
def dashboard(request):
    """Role-aware home dashboard."""
    # Short welcome text for each user role
    role_summaries = {
        UserRole.TEACHER: (
            "Record school signals and track youth cases in your governorate."
        ),
        UserRole.COUNSELOR: (
            "Review cases in your assigned region, plan interventions, and coordinate follow-ups."
        ),
        UserRole.PLATFORM_ADMIN: (
            "Manage staff accounts and monitor platform activity nationwide."
        ),
    }
    # Show region photo for teachers and counselors
    regional_visual = None
    if request.user.governorate and request.user.role in (
        UserRole.TEACHER,
        UserRole.COUNSELOR,
    ):
        regional_visual = prepare_regional_visual(
            request.user.governorate,
            label=request.user.get_governorate_display(),
        )

    # Extra widgets for teacher dashboards
    teacher_updates = []
    teacher_progress = []
    if request.user.is_teacher:
        teacher_updates = CaseService.teacher_region_updates(request.user)
        teacher_progress = CaseService.teacher_progress_snapshot(request.user)

    return render(
        request,
        "core/dashboard.html",
        {
            "greeting_name": _greeting_name(request.user),
            "summary": role_summaries.get(
                request.user.role,
                "Welcome to Hope Bridge.",
            ),
            "user": request.user,
            "metrics": CaseService.dashboard_metrics(request.user),
            "health_stats": HealthService.dashboard_stats(request.user),
            "regional_visual": regional_visual,
            "school_hero": SCHOOL_HERO,
            "counselor_hero": get_counselor_hero(),
            "teacher_updates": teacher_updates,
            "teacher_progress": teacher_progress,
        },
    )


@login_required
@role_required(UserRole.PLATFORM_ADMIN)
def platform_insights(request):
    """Interactive national analytics — platform admin only."""
    insights = build_platform_insights()
    return render(
        request,
        "core/insights.html",
        {
            "insights": insights,
            "school_hero": SCHOOL_HERO,
        },
    )


@login_required
@role_required(UserRole.PLATFORM_ADMIN)
@require_GET
def export_platform_pdf(request):
    """National operations PDF — platform admin only."""
    pdf_bytes = build_platform_report_pdf(user=request.user)
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="hope_bridge_platform_report.pdf"'
    return response


@require_GET
def health_check(request):
    """
    Service health indicator (Track D).
    Returns DB connectivity and basic app status.
    """
    # Check that the database is reachable
    db_ok = False
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        db_ok = True
    except Exception as exc:
        logger.error(
            "Health check database failure",
            extra={
                "correlation_id": getattr(request, "correlation_id", None),
                "action": "health_check",
                "result": "failure",
            },
            exc_info=exc,
        )

    status = "healthy" if db_ok else "degraded"
    code = 200 if db_ok else 503
    return JsonResponse(
        {
            "status": status,
            "database": "ok" if db_ok else "unavailable",
            "platform": "hope_bridge",
        },
        status=code,
    )


# Custom error pages with friendly messages
def error_403(request, exception=None):
    message = (
        friendly_error_message(exception, context="general")
        if exception
        else PERMISSION_DENIED
    )
    return render(request, "403.html", {"message": message}, status=403)


def error_404(request, exception=None):
    return render(
        request,
        "404.html",
        {"message": "The page you requested could not be found."},
        status=404,
    )


def error_500(request):
    return render(
        request,
        "500.html",
        {"message": GENERIC_FAILURE},
        status=500,
    )
