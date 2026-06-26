from django.conf import settings


# Site name and tagline for all templates
# Site name and tagline for all templates
def platform_branding(request):
    return {
        "platform_name": settings.PLATFORM_NAME,
        "platform_tagline": settings.PLATFORM_TAGLINE,
    }


def navigation(request):
    """Active nav hints for Bootstrap navbar."""
    # Guests get empty nav hints
    # Guests get empty nav hints
    if not request.user.is_authenticated:
        return {
            "nav_url_name": "",
            "nav_namespace": "",
            "nav_section": "",
            "user_profile": None,
        }

    from accounts.models import UserProfile

    user_profile, _ = UserProfile.objects.get_or_create(user=request.user)

    # Teachers see recent case alerts in the navbar
    # Teachers see recent case alerts in the navbar
    teacher_nav_alerts = []
    teacher_alert_count = 0
    if request.user.is_authenticated and request.user.is_teacher and request.user.governorate:
        from cases.services import CaseService

        teacher_nav_alerts = CaseService.teacher_region_updates(request.user, limit=12)
        teacher_alert_count = len(teacher_nav_alerts)

    match = request.resolver_match
    url_name = match.url_name if match else ""
    namespace = match.app_name if match else ""

    # Map URL names to navbar sections
    # Map URL names to navbar sections
    cases_urls = {
        ("cases", "list"),
        ("cases", "detail"),
        ("cases", "intake"),
        ("cases", "import"),
        ("cases", "intervention_list"),
        ("cases", "export"),
        ("cases", "activity"),
    }
    alerts_urls = {
        ("cases", "risk_policy"),
        ("cases", "risk_monitoring"),
        ("health", "follow_up_list"),
    }

    key = (namespace, url_name)
    section = ""
    if namespace == "core" and url_name == "dashboard":
        section = "dashboard"
    elif key in cases_urls:
        section = "cases"
    elif key in alerts_urls:
        section = "alerts"
    elif namespace == "accounts" and url_name == "profile":
        section = "profile"
    elif namespace == "accounts" and url_name in ("provision_user", "staff_directory"):
        section = "admin"
    elif namespace == "core" and url_name == "insights":
        section = "insights"

    return {
        "nav_url_name": url_name,
        "nav_namespace": namespace,
        "nav_section": section,
        "user_profile": user_profile,
        "teacher_nav_alerts": teacher_nav_alerts,
        "teacher_alert_count": teacher_alert_count,
    }
