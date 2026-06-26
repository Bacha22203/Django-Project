from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from cases.services import CaseService
from core.constants import UserRole
from health.forms import AppointmentForm, AppointmentStatusForm, ReferralForm
from health.models import CrossSectorReferral, FollowUpAppointment
from health.services import HealthService, ReferralService


@login_required
@role_required(UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)
def follow_up_list(request):
    """All follow-up sessions — Scenario 2 monitoring view."""
    # Manual scan for overdue sessions
    if request.method == "POST" and request.POST.get("action") == "scan_missed":
        count = HealthService.scan_missed_appointments(
            actor=request.user,
            correlation_id=getattr(request, "correlation_id", None),
        )
        messages.info(request, f"Checked overdue sessions — {count} marked as missed with reminders sent.")

    # List upcoming and past sessions
    appointments = FollowUpAppointment.objects.select_related(
        "case", "created_by"
    ).order_by("scheduled_at")

    stats = HealthService.dashboard_stats()
    return render(
        request,
        "health/follow_up_list.html",
        {
            "appointments": appointments[:100],
            "stats": stats,
        },
    )


@login_required
@role_required(UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)
def referrals_list(request):
    """Open cross-sector referrals — school ↔ health handoffs."""
    # Show pending handoffs only
    referrals = (
        CrossSectorReferral.objects.filter(
            status=CrossSectorReferral.Status.PENDING,
        )
        .select_related("case", "created_by")
        .order_by("-created_at")
    )
    return render(
        request,
        "health/referrals_list.html",
        {"referrals": referrals[:100]},
    )
