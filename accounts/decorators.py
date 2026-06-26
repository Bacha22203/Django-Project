"""Role-based access decorators (Track B)."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from core.constants import UserRole
from governance.models import AuditLog
from governance.services import AuditService


# Wrap a view so only users with certain roles can open it.
def role_required(*allowed_roles):
    """Restrict view to users with one of the given roles."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if user.role not in allowed_roles:
                AuditService.log(
                    actor=user,
                    action="unauthorized_access_attempt",
                    target_type="view",
                    target_id=view_func.__name__,
                    result=AuditLog.Result.BLOCKED,
                    reason=f"Role '{user.role}' not in {allowed_roles}",
                    correlation_id=getattr(request, "correlation_id", None),
                    ip_address=_client_ip(request),
                )
                raise PermissionDenied(
                    "You do not have permission to access this resource."
                )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


# Shortcut: only platform admins can access the view.
def platform_admin_required(view_func):
    return role_required(UserRole.PLATFORM_ADMIN)(view_func)


# Read the visitor's IP address from the request (works behind a proxy too).
def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
