"""Counselor-facing AI recommendation views."""

import json
import logging
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from accounts.decorators import role_required
from cases.case_detail_helpers import is_htmx
from cases.models import YouthCase
from cases.services import CaseService
from core.constants import UserRole
from core.user_messages import friendly_error_message
from recommendations.document_loader import INDEX_FILE_PATTERN, knowledge_base_dir
from recommendations.models import InterventionRecommendation
from recommendations.recommendation_service import (
    RecommendationPermissionError,
    approve_recommendation,
    generate_for_case,
    reject_recommendation,
)
from recommendations.schemas import RecommendationPayload

logger = logging.getLogger("hope_youth")


def _get_case_for_supervisor(request, case_code: str) -> YouthCase:
    return get_object_or_404(
        CaseService.cases_for_user(request.user),
        case_code=case_code,
    )


def _panel_context(case, user, recommendation=None, alert=None):
    latest = (
        recommendation
        or case.ai_recommendations.filter(
            status=InterventionRecommendation.Status.DRAFT
        ).first()
    )
    return {
        "case": case,
        "ai_recommendation": latest,
        "ai_payload": RecommendationPayload.model_validate(latest.payload)
        if latest
        else None,
        "panel_alert": alert,
        "show_ai_panel": user.role in (UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)
        and case.risk_level in ("high", "medium")
        and case.status != "closed",
    }


@login_required
@role_required(UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)
@require_http_methods(["POST"])
def generate_recommendation(request, case_code):
    case = _get_case_for_supervisor(request, case_code)
    try:
        record = generate_for_case(
            case=case,
            actor=request.user,
            correlation_id=getattr(request, "correlation_id", None),
        )
        alert = {
            "level": "success",
            "message": (
                "Support draft ready for your review."
                if record.source == InterventionRecommendation.Source.LLM
                else "Backup support draft ready for your review."
            ),
        }
    except RecommendationPermissionError as exc:
        alert = {"level": "danger", "message": friendly_error_message(exc)}
        record = None
    except Exception as exc:
        logger.warning(
            "Support draft generation failed",
            extra={"case_code": case.case_code, "error": str(exc)[:500]},
            exc_info=exc,
        )
        alert = {
            "level": "danger",
            "message": friendly_error_message(exc, context="recommendation_generate"),
        }
        record = None

    ctx = _panel_context(case, request.user, recommendation=record, alert=alert)
    template = "recommendations/partials/ai_panel.html"
    if is_htmx(request):
        return render(request, template, ctx)
    messages.info(request, ctx["panel_alert"]["message"] if alert else "Done.")
    return redirect("cases:detail", case_code=case.case_code)


@login_required
@role_required(UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)
@require_http_methods(["POST"])
def approve_recommendation_view(request, recommendation_id):
    recommendation = get_object_or_404(InterventionRecommendation, pk=recommendation_id)
    case = _get_case_for_supervisor(request, recommendation.case.case_code)
    if recommendation.case_id != case.pk:
        raise Http404

    edited_payload = None
    raw = request.POST.get("edited_payload", "").strip()
    if raw:
        try:
            edited_payload = json.loads(raw)
            RecommendationPayload.model_validate(edited_payload)
        except (json.JSONDecodeError, ValueError) as exc:
            ctx = _panel_context(
                case,
                request.user,
                recommendation=recommendation,
                alert={
                    "level": "danger",
                    "message": friendly_error_message(exc, context="recommendation_approve"),
                },
            )
            return render(request, "recommendations/partials/ai_panel.html", ctx)

    try:
        approve_recommendation(
            recommendation=recommendation,
            actor=request.user,
            edited_payload=edited_payload,
            reviewer_notes=request.POST.get("reviewer_notes", ""),
            correlation_id=getattr(request, "correlation_id", None),
        )
        alert = {
            "level": "success",
            "message": "Recommendation approved and support plans saved.",
        }
        case.refresh_from_db()
        ctx = _panel_context(case, request.user, recommendation=None, alert=alert)
        if is_htmx(request):
            from cases.case_detail_helpers import build_case_detail_context
            from django.template.loader import render_to_string

            html = render_to_string("recommendations/partials/ai_panel.html", ctx, request=request)
            detail_ctx = build_case_detail_context(case, request.user)
            html += render_to_string("cases/partials/case_records.html", detail_ctx, request=request)
            html += render_to_string("cases/partials/case_timeline.html", detail_ctx, request=request)
            return HttpResponse(html)
    except (RecommendationPermissionError, ValueError) as exc:
        ctx = _panel_context(
            case,
            request.user,
            recommendation=recommendation,
            alert={
                "level": "danger",
                "message": friendly_error_message(exc, context="recommendation_approve"),
            },
        )

    if is_htmx(request):
        return render(request, "recommendations/partials/ai_panel.html", ctx)
    return redirect("cases:detail", case_code=case.case_code)


@login_required
@role_required(UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)
@require_http_methods(["POST"])
def reject_recommendation_view(request, recommendation_id):
    recommendation = get_object_or_404(InterventionRecommendation, pk=recommendation_id)
    case = _get_case_for_supervisor(request, recommendation.case.case_code)

    try:
        reject_recommendation(
            recommendation=recommendation,
            actor=request.user,
            reviewer_notes=request.POST.get("reviewer_notes", ""),
            correlation_id=getattr(request, "correlation_id", None),
        )
        alert = {"level": "warning", "message": "Support draft rejected."}
    except (RecommendationPermissionError, ValueError) as exc:
        alert = {
            "level": "danger",
            "message": friendly_error_message(exc, context="recommendation_reject"),
        }

    ctx = _panel_context(case, request.user, recommendation=None, alert=alert)
    if is_htmx(request):
        return render(request, "recommendations/partials/ai_panel.html", ctx)
    return redirect("cases:detail", case_code=case.case_code)


@login_required
@role_required(UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)
@require_GET
def source_document(request):
    filename = request.GET.get("file", "")
    if not INDEX_FILE_PATTERN.match(filename):
        raise Http404
    path = knowledge_base_dir() / filename
    if not path.is_file():
        raise Http404
    response = FileResponse(
        open(path, "rb"),
        content_type="application/pdf",
        as_attachment=False,
        filename=filename,
    )
    page = request.GET.get("page")
    if page and page.isdigit():
        response["Content-Disposition"] = f'inline; filename="{filename}#page={page}"'
    return response
