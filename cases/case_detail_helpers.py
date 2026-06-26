"""Case detail context, workflow hints, and HTMX-friendly POST handling."""



from django.shortcuts import get_object_or_404



from cases.forms import InterventionForm, StatusTransitionForm

from cases.models import CaseStatus, YouthCase

from cases.services import CaseService

from cases.state_machine import ALLOWED_TRANSITIONS

from core.constants import UserRole

from core.user_messages import friendly_error_message

from health.forms import AppointmentForm, AppointmentStatusForm, ReferralForm

from health.models import FollowUpAppointment

from health.services import HealthService, ReferralService



# Case statuses where health panels are shown

HEALTH_ACTIVE_STATUSES = {

    CaseStatus.IN_REVIEW,

    CaseStatus.INTERVENTION,

    CaseStatus.FOLLOW_UP,

    CaseStatus.REFERRAL,

}



# Short guidance text shown at each workflow step

WORKFLOW_HINTS = {

    CaseStatus.NEW: (

        "Step 1 — Review",

        "Move status to In review after reading school facts and concern level.",

    ),

    CaseStatus.IN_REVIEW: (

        "Step 2 — Plan",

        "Add a support plan with explanation, then move to Intervention or Referral.",

    ),

    CaseStatus.INTERVENTION: (

        "Step 3 — Act",

        "Schedule health follow-up or create a cross-sector referral when needed.",

    ),

    CaseStatus.REFERRAL: (

        "Cross-sector handoff",

        "Track referral progress and schedule follow-up when the other team accepts.",

    ),

    CaseStatus.FOLLOW_UP: (

        "Step 4 — Monitor",

        "Update session status; missed sessions trigger reminders on the Follow-ups page.",

    ),

    CaseStatus.CLOSED: (

        "Closed",

        "This case is archived. Re-open only with a documented reason.",

    ),

}





def workflow_hint(case: YouthCase) -> dict:

    title, detail = WORKFLOW_HINTS.get(case.status, ("Workflow", ""))

    return {"title": title, "detail": detail}





def role_flags(user) -> dict:

    can_counsel = user.role in (UserRole.COUNSELOR, UserRole.PLATFORM_ADMIN)

    return {

        "can_counsel": can_counsel,

    }





def case_status_allows_health(case: YouthCase) -> bool:

    return case.status in HEALTH_ACTIVE_STATUSES





def fresh_forms(case: YouthCase) -> dict:

    return {

        "transition_form": StatusTransitionForm(initial={"to_status": case.status}),

        "intervention_form": InterventionForm(),

        "appointment_form": AppointmentForm(),

        "status_form": AppointmentStatusForm(),

        "referral_form": ReferralForm(),

    }





# Build all template data for the case detail page

def build_case_detail_context(case: YouthCase, user, forms_override: dict | None = None) -> dict:

    flags = role_flags(user)

    forms = fresh_forms(case)

    panel_alert = None

    appt = None

    if forms_override:

        panel_alert = forms_override.get("panel_alert")

        appt = forms_override.get("appt")

        for key, val in forms_override.items():

            if key.endswith("_form"):

                forms[key] = val



    from recommendations.models import InterventionRecommendation

    from recommendations.schemas import RecommendationPayload



    # AI draft recommendation for high/medium risk cases

    ai_recommendation = case.ai_recommendations.filter(

        status=InterventionRecommendation.Status.DRAFT

    ).first()

    ai_payload = None

    if ai_recommendation:

        ai_payload = RecommendationPayload.model_validate(ai_recommendation.payload)



    show_ai_panel = (

        flags["can_counsel"]

        and case.risk_level in ("high", "medium")

        and case.status != CaseStatus.CLOSED

    )



    return {

        "case": case,

        "events": case.events.select_related("actor"),

        "interventions": case.interventions.select_related("created_by"),

        "education": getattr(case, "education", None),

        "appointments": case.appointments.all(),

        "referrals": case.referrals.all(),

        "allowed_next": ALLOWED_TRANSITIONS.get(case.status, set()),

        "workflow": workflow_hint(case),

        "show_health_panels": flags["can_counsel"] and case_status_allows_health(case),

        "show_ai_panel": show_ai_panel,

        "ai_recommendation": ai_recommendation,

        "ai_payload": ai_payload,

        "panel_alert": panel_alert,

        "appt": appt,

        **flags,

        **forms,

    }





def _alert(level: str, message: str) -> dict:

    return {"panel_alert": {"level": level, "message": message}}





def handle_case_post(request, case: YouthCase, user) -> tuple[dict | None, str | None]:

    """

    Process POST for case detail. Returns (forms_override, panel_template_name).

    panel_template_name is the partial to re-render; None if unhandled.

    """

    action = request.POST.get("action")

    health_action = request.POST.get("health_action")

    panel = request.POST.get("panel", "")

    flags = role_flags(user)

    forms_override: dict = {}

    alert_ctx: dict = {}



    try:

        # Schedule a health follow-up session

        if health_action == "schedule" and flags["can_counsel"]:

            form = AppointmentForm(request.POST)

            forms_override["appointment_form"] = form

            if not case_status_allows_health(case):

                alert_ctx = _alert(

                    "warning",

                    "Move the case to In review or Intervention before scheduling follow-up.",

                )

                return {**forms_override, **alert_ctx}, "cases/partials/panel_schedule.html"

            if form.is_valid():

                HealthService.schedule_appointment(

                    case=case,

                    actor=user,

                    scheduled_at=form.cleaned_data["scheduled_at"],

                    session_notes=form.cleaned_data.get("session_notes", ""),

                    correlation_id=getattr(request, "correlation_id", None),

                )

                case.refresh_from_db()

                forms_override["appointment_form"] = AppointmentForm()

                alert_ctx = _alert("success", "Follow-up session scheduled.")

            else:

                alert_ctx = _alert("danger", "Please fix the errors below.")

            return {**forms_override, **alert_ctx}, "cases/partials/panel_schedule.html"



        # Update status on an existing appointment

        if health_action == "update_status" and flags["can_counsel"]:

            form = AppointmentStatusForm(request.POST)

            appt = get_object_or_404(

                FollowUpAppointment,

                pk=request.POST.get("appointment_id"),

                case=case,

            )

            forms_override["status_form"] = form

            forms_override["appt"] = appt

            if form.is_valid():

                HealthService.update_appointment_status(

                    appointment=appt,

                    actor=user,

                    new_status=form.cleaned_data["status"],

                    wellbeing_score=form.cleaned_data.get("wellbeing_score"),

                    correlation_id=getattr(request, "correlation_id", None),

                )

                case.refresh_from_db()

                forms_override["status_form"] = AppointmentStatusForm()

                forms_override["appt"] = appt

                alert_ctx = _alert("success", "Session status updated.")

            else:

                alert_ctx = _alert("danger", "Please fix the errors below.")

            return (

                {**forms_override, **alert_ctx},

                "cases/partials/panel_appt_wrapper.html",

            )



        # Create a cross-sector referral

        if health_action == "referral" and flags["can_counsel"]:

            form = ReferralForm(request.POST)

            forms_override["referral_form"] = form

            if form.is_valid():

                ReferralService.create_referral(

                    case=case,

                    actor=user,

                    to_sector=form.cleaned_data["to_sector"],

                    reason=form.cleaned_data["reason"],

                    correlation_id=getattr(request, "correlation_id", None),

                )

                case.refresh_from_db()

                forms_override["referral_form"] = ReferralForm()

                alert_ctx = _alert("success", "Cross-sector referral created.")

            else:

                alert_ctx = _alert("danger", "Please fix the errors below.")

            return {**forms_override, **alert_ctx}, "cases/partials/panel_referral.html"



        # Change case workflow status

        if action == "transition" and flags["can_counsel"]:

            form = StatusTransitionForm(request.POST)

            forms_override["transition_form"] = form

            if form.is_valid():

                CaseService.transition_status(

                    case=case,

                    actor=user,

                    to_status=form.cleaned_data["to_status"],

                    reason=form.cleaned_data.get("reason", ""),

                    correlation_id=getattr(request, "correlation_id", None),

                )

                case.refresh_from_db()

                forms_override["transition_form"] = StatusTransitionForm(

                    initial={"to_status": case.status}

                )

                alert_ctx = _alert("success", "Case status updated.")

            else:

                alert_ctx = _alert("danger", "Please fix the errors below.")

            return {**forms_override, **alert_ctx}, "cases/partials/panel_transition.html"



        # Add a support plan

        if action == "intervention" and flags["can_counsel"]:

            form = InterventionForm(request.POST)

            forms_override["intervention_form"] = form

            if form.is_valid():

                CaseService.add_intervention(

                    case=case,

                    actor=user,

                    title=form.cleaned_data["title"],

                    explanation=form.cleaned_data["explanation"],

                    priority_order=form.cleaned_data["priority_order"],

                    correlation_id=getattr(request, "correlation_id", None),

                )

                case.refresh_from_db()

                forms_override["intervention_form"] = InterventionForm()

                alert_ctx = _alert("success", "Support plan recorded.")

            else:

                alert_ctx = _alert("danger", "Please fix the errors below.")

            return {**forms_override, **alert_ctx}, "cases/partials/panel_intervention.html"



    except PermissionError as exc:

        panel_map = {

            "schedule": "cases/partials/panel_schedule.html",

            "referral": "cases/partials/panel_referral.html",

            "transition": "cases/partials/panel_transition.html",

            "intervention": "cases/partials/panel_intervention.html",

        }

        tmpl = panel_map.get(panel, "cases/partials/panel_transition.html")

        return (

            {**forms_override, **_alert("danger", friendly_error_message(exc))},

            tmpl,

        )



    return None, None





def is_htmx(request) -> bool:

    return request.headers.get("HX-Request") == "true"

