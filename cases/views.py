"""Case detail view and searchable activity log."""



import csv



from django.contrib import messages

from django.contrib.auth.decorators import login_required

from django.http import HttpResponse

from django.shortcuts import get_object_or_404, redirect, render

from django.urls import reverse

from django.template.loader import render_to_string

from django.views.decorators.http import require_GET, require_http_methods



from accounts.decorators import role_required

from cases.case_detail_helpers import (

    build_case_detail_context,

    handle_case_post,

    is_htmx,

)

from cases.forms import (

    ActivitySearchForm,

    CaseFilterForm,

    CaseIntakeForm,

    CsvImportForm,

    RiskPolicyForm,

)

from cases.models import CaseEvent, CaseStatus, YouthCase

from cases.services import CaseService, ImportService, ImportValidationError

from core.constants import UserRole

from core.governorate_visuals import get_governorate_label, prepare_regional_visual

from core.pdf_reports import build_case_detail_pdf, build_cases_list_pdf

from core.privacy import redact_identifier

from core.user_messages import friendly_error_message





# HTMX helpers — redirect or refresh page sections without full reload

def _htmx_redirect(url: str) -> HttpResponse:

    response = HttpResponse()

    response["HX-Redirect"] = url

    return response





def _htmx_oob_response(request, case, user, forms_override, partial_template):

    """Return panel HTML plus out-of-band updates for timeline, status, records."""

    ctx = build_case_detail_context(case, user, forms_override)

    html = render_to_string(partial_template, ctx, request=request)

    if ctx.get("panel_alert") and ctx["panel_alert"]["level"] == "success":

        html += render_to_string("cases/partials/case_timeline.html", ctx, request=request)

        html += render_to_string("cases/partials/case_status_card.html", ctx, request=request)

        html += render_to_string("cases/partials/case_workflow_banner_oob.html", ctx, request=request)

        html += render_to_string("cases/partials/case_records.html", ctx, request=request)

    return HttpResponse(html)





@login_required

def case_list(request):

    qs = CaseService.cases_for_user(request.user)

    form = CaseFilterForm(request.GET or None)

    if form.is_valid():

        if form.cleaned_data.get("status"):

            qs = qs.filter(status=form.cleaned_data["status"])

        if form.cleaned_data.get("risk_level"):

            qs = qs.filter(risk_level=form.cleaned_data["risk_level"])

        if form.cleaned_data.get("governorate"):

            qs = qs.filter(governorate=form.cleaned_data["governorate"])



    stats = {

        "total": qs.count(),

        "high_risk": qs.filter(risk_level="high").count(),

        "open": qs.exclude(status=CaseStatus.CLOSED).count(),

        "new": qs.filter(status=CaseStatus.NEW).count(),

    }

    regional_visual = None

    if request.user.is_teacher and request.user.governorate:

        regional_visual = prepare_regional_visual(

            request.user.governorate,

            label=request.user.get_governorate_display(),

        )

    elif form.is_valid() and form.cleaned_data.get("governorate"):

        gov_code = form.cleaned_data["governorate"]

        regional_visual = prepare_regional_visual(

            gov_code,

            label=get_governorate_label(gov_code),

        )

    return render(

        request,

        "cases/case_list.html",

        {"cases": qs[:100], "filter_form": form, "stats": stats, "regional_visual": regional_visual},

    )





@login_required

@require_http_methods(["GET", "POST"])

def case_detail(request, case_code):

    case = get_object_or_404(

        CaseService.cases_for_user(request.user),

        case_code=case_code,

    )



    if request.method == "POST":

        forms_override, partial = handle_case_post(request, case, request.user)

        if partial:

            case.refresh_from_db()

            if is_htmx(request):

                return _htmx_oob_response(

                    request, case, request.user, forms_override, partial

                )

            level = (forms_override or {}).get("panel_alert", {}).get("level", "info")

            msg = (forms_override or {}).get("panel_alert", {}).get("message", "Saved.")

            if level == "success":

                messages.success(request, msg)

            elif level == "danger":

                messages.error(request, msg)

            else:

                messages.warning(request, msg)

            panel = request.POST.get("panel", "")

            anchor = f"#panel-{panel}" if panel else ""

            return redirect(f"{request.path}{anchor}")



    ctx = build_case_detail_context(case, request.user)

    return render(request, "cases/case_detail.html", ctx)





@login_required

def activity_log(request):

    """Searchable case activity across all cases the user may access."""

    allowed_cases = CaseService.cases_for_user(request.user)

    form = ActivitySearchForm(request.GET or None)

    events = CaseEvent.objects.filter(case__in=allowed_cases).select_related(

        "case", "actor"

    )



    if form.is_valid():

        if form.cleaned_data.get("case_code"):

            events = events.filter(

                case__case_code__icontains=form.cleaned_data["case_code"].strip()

            )

        if form.cleaned_data.get("pseudonym"):

            events = events.filter(

                case__pseudonym__icontains=form.cleaned_data["pseudonym"].strip()

            )

        if form.cleaned_data.get("date_from"):

            events = events.filter(created_at__date__gte=form.cleaned_data["date_from"])

        if form.cleaned_data.get("date_to"):

            events = events.filter(created_at__date__lte=form.cleaned_data["date_to"])

        if form.cleaned_data.get("event_type"):

            events = events.filter(event_type=form.cleaned_data["event_type"])



    events_qs = events.order_by("-created_at")

    total = events_qs.count()

    events = list(events_qs[:200])



    return render(

        request,

        "cases/activity_log.html",

        {"form": form, "events": events, "total": total},

    )





@login_required

@role_required(UserRole.TEACHER, UserRole.PLATFORM_ADMIN)

@require_http_methods(["GET", "POST"])

def case_intake(request):

    form = CaseIntakeForm(request.POST or None, actor=request.user)

    ctx = {"form": form, "panel_alert": None}



    if request.method == "POST":

        if form.is_valid():

            try:

                case = CaseService.create_case_from_intake(

                    actor=request.user,

                    correlation_id=getattr(request, "correlation_id", None),

                    **form.cleaned_data,

                )

                detail_url = reverse("cases:detail", args=[case.case_code])

                if is_htmx(request):

                    return _htmx_redirect(detail_url)

                messages.success(

                    request, f"Case {case.case_code} created with risk assessment."

                )

                return redirect(detail_url)

            except PermissionError as exc:

                ctx["panel_alert"] = {

                    "level": "danger",

                    "message": friendly_error_message(exc, context="case_intake"),

                }

            except Exception as exc:

                ctx["panel_alert"] = {

                    "level": "danger",

                    "message": friendly_error_message(exc, context="case_intake"),

                }

        elif is_htmx(request):

            ctx["panel_alert"] = {

                "level": "danger",

                "message": "Please fix the errors below.",

            }



        if is_htmx(request):

            return render(request, "cases/partials/intake_panel.html", ctx)



        if ctx["panel_alert"]:

            messages.error(request, ctx["panel_alert"]["message"])



    return render(request, "cases/case_intake.html", ctx)





@login_required

@role_required(UserRole.TEACHER, UserRole.PLATFORM_ADMIN)

@require_http_methods(["GET", "POST"])

def csv_import(request):

    form = CsvImportForm(request.POST or None, request.FILES or None)

    ctx = {"form": form, "panel_alert": None}



    if request.method == "POST":

        if form.is_valid():

            try:

                result = ImportService.import_education_csv(

                    actor=request.user,

                    file_content=form.cleaned_data["file"].read(),

                    correlation_id=getattr(request, "correlation_id", None),

                )

                msg = (

                    f"Import complete — {result['created']} student"

                    f"{'' if result['created'] == 1 else 's'} added."

                )

                if is_htmx(request):

                    return _htmx_redirect(reverse("cases:list"))

                messages.success(request, msg)

                for err in result.get("errors", []):

                    messages.warning(request, err)

                return redirect("cases:list")

            except ImportValidationError as exc:

                ctx["panel_alert"] = {

                    "level": "danger",

                    "message": friendly_error_message(exc, context="csv_import"),

                }

            except PermissionError as exc:

                ctx["panel_alert"] = {

                    "level": "danger",

                    "message": str(exc),

                }

        elif is_htmx(request):

            ctx["panel_alert"] = {

                "level": "danger",

                "message": "Please choose a CSV file to upload.",

            }



        if is_htmx(request):

            return render(request, "cases/partials/import_panel.html", ctx)



        if ctx["panel_alert"]:

            messages.error(request, ctx["panel_alert"]["message"])



    return render(request, "cases/csv_import.html", ctx)





@login_required

@role_required(UserRole.COUNSELOR)

def risk_policy_edit(request):

    policy = CaseService.get_active_policy()

    form = RiskPolicyForm(request.POST or None, instance=policy)

    if request.method == "POST" and form.is_valid():

        policy = form.save(commit=False)

        policy.updated_by = request.user

        policy.save()

        messages.success(

            request,

            "Alert levels saved. New cases will use these score ranges.",

        )

        return redirect("cases:risk_policy")

    return render(

        request,

        "cases/risk_policy.html",

        {"form": form, "policy": policy},

    )





@login_required

@require_GET

def export_cases_csv(request):

    """Export filtered case list for reporting (Scenario 1)."""

    qs = CaseService.cases_for_export(request.user)

    status = request.GET.get("status")

    risk_level = request.GET.get("risk_level")

    governorate = request.GET.get("governorate")

    if status:

        qs = qs.filter(status=status)

    if risk_level:

        qs = qs.filter(risk_level=risk_level)

    if governorate:

        qs = qs.filter(governorate=governorate)



    response = HttpResponse(content_type="text/csv")

    response["Content-Disposition"] = 'attachment; filename="hope_bridge_cases.csv"'

    writer = csv.writer(response)

    writer.writerow(

        [

            "case_code",

            "pseudonym",

            "age",

            "governorate",

            "status",

            "risk_level",

            "risk_score",

            "school_name",

            "created_at",

        ]

    )

    for case in qs.iterator():

        writer.writerow(

            [

                case.case_code,

                redact_identifier(case.pseudonym, request.user.role),

                case.age,

                case.governorate,

                case.status,

                case.risk_level,

                case.risk_score,

                case.school_name,

                case.created_at.isoformat(),

            ]

        )

    return response





# Shared filter logic for PDF and CSV exports

def _filtered_cases_queryset(user, request):

    qs = CaseService.cases_for_export(user)

    status = request.GET.get("status")

    risk_level = request.GET.get("risk_level")

    governorate = request.GET.get("governorate")

    if status:

        qs = qs.filter(status=status)

    if risk_level:

        qs = qs.filter(risk_level=risk_level)

    if governorate:

        qs = qs.filter(governorate=governorate)

    return qs





@login_required

@require_GET

def export_cases_pdf(request):

    """Styled PDF case register — respects role scope and filters."""

    qs = _filtered_cases_queryset(request.user, request)

    cases = list(qs[:200])

    filter_parts = []

    if request.GET.get("status"):

        filter_parts.append(f"status={request.GET['status']}")

    if request.GET.get("risk_level"):

        filter_parts.append(f"risk={request.GET['risk_level']}")

    if request.GET.get("governorate"):

        filter_parts.append(f"region={request.GET['governorate']}")

    filter_note = "Filters: " + ", ".join(filter_parts) if filter_parts else ""



    pdf_bytes = build_cases_list_pdf(user=request.user, cases=cases, filter_note=filter_note)

    response = HttpResponse(pdf_bytes, content_type="application/pdf")

    response["Content-Disposition"] = 'attachment; filename="hope_bridge_cases.pdf"'

    return response





@login_required

@require_GET

def export_case_pdf(request, case_code):

    """Single-case PDF — counselor gets full detail + AI draft; teacher gets school signals."""

    case = get_object_or_404(

        CaseService.cases_for_user(request.user),

        case_code=case_code,

    )

    pdf_bytes = build_case_detail_pdf(user=request.user, case=case)

    response = HttpResponse(pdf_bytes, content_type="application/pdf")

    response["Content-Disposition"] = f'attachment; filename="hope_bridge_{case.case_code}.pdf"'

    return response





@login_required

@role_required(UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)

def intervention_priority_list(request):

    """Prioritized intervention list — high risk cases first (Scenario 1)."""

    cases = (

        CaseService.cases_for_user(request.user)

        .filter(risk_level__in=["high", "medium"])

        .exclude(status=CaseStatus.CLOSED)

        .order_by("-risk_score", "-updated_at")

    )

    stats = {

        "high": cases.filter(risk_level="high").count(),

        "medium": cases.filter(risk_level="medium").count(),

        "total": cases.count(),

    }

    return render(

        request,

        "cases/intervention_list.html",

        {"cases": cases, "stats": stats},

    )





@login_required

@role_required(UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)

def risk_monitoring(request):

    """Dashboard view of cases by concern level (Alerts menu)."""

    qs = CaseService.cases_for_user(request.user).exclude(status=CaseStatus.CLOSED)

    high = qs.filter(risk_level="high").order_by("-risk_score")[:20]

    medium = qs.filter(risk_level="medium").order_by("-risk_score")[:20]

    low_count = qs.filter(risk_level="low").count()

    return render(

        request,

        "cases/risk_monitoring.html",

        {

            "high_cases": high,

            "medium_cases": medium,

            "low_count": low_count,

            "total_open": qs.count(),

        },

    )

