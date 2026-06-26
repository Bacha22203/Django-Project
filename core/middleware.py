"""Request middleware: correlation IDs, session activity, and friendly errors."""

# Imports for logging, ids, auth, and error pages
import logging
import uuid

from django.conf import settings
from django.contrib.auth import logout
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from core.user_messages import GENERIC_FAILURE, friendly_error_message

logger = logging.getLogger("hope_youth")

# Tell browsers not to keep cached pages after logout
NO_STORE_HEADERS = {
    "Cache-Control": "no-store, no-cache, must-revalidate, private, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0",
}


def add_no_store_headers(response):
    """Prevent browsers from serving cached pages after logout (bfcache/history)."""
    for key, value in NO_STORE_HEADERS.items():
        response[key] = value
    response["Vary"] = "Cookie"
    return response


class CorrelationIdMiddleware:
    """Attach a correlation id to every request for structured logs (Track D)."""

    HEADER = "HTTP_X_CORRELATION_ID"
    RESPONSE_HEADER = "X-Correlation-ID"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Use incoming id or make a new one for this request
        correlation_id = request.META.get(self.HEADER) or str(uuid.uuid4())
        request.correlation_id = correlation_id

        response = self.get_response(request)
        response[self.RESPONSE_HEADER] = correlation_id
        return response


class SessionActivityMiddleware:
    """
    Enforce idle session timeout (Track B).
    Complements SESSION_COOKIE_AGE with explicit last-activity tracking.
    """

    SESSION_KEY = "_last_activity_ts"

    def __init__(self, get_response):
        self.get_response = get_response
        self.timeout_seconds = settings.SESSION_COOKIE_AGE

    def __call__(self, request):
        # Log out users who have been idle too long
        if request.user.is_authenticated:
            now = timezone.now().timestamp()
            last = request.session.get(self.SESSION_KEY)
            if last and (now - last) > self.timeout_seconds:
                logger.info(
                    "Session expired due to inactivity",
                    extra={
                        "correlation_id": getattr(request, "correlation_id", None),
                        "user_id": request.user.pk,
                        "action": "session_timeout",
                        "result": "logout",
                    },
                )
                logout(request)
                request.session.flush()
                response = redirect(reverse("accounts:login") + "?session=expired")
                return add_no_store_headers(response)
            request.session[self.SESSION_KEY] = now

        return self.get_response(request)


class NoCacheAuthenticatedMiddleware:
    """
    Mark authenticated HTML responses as non-cacheable so the browser back button
    cannot show a stale dashboard after logout.
    """

    AUTH_PATH_PREFIXES = ("/accounts/login/", "/accounts/logout/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        content_type = response.get("Content-Type", "")
        if "text/html" not in content_type:
            return response

        # Only add no-cache headers for logged-in users and auth pages
        if request.user.is_authenticated or request.path.startswith(self.AUTH_PATH_PREFIXES):
            return add_no_store_headers(response)
        return response


class FriendlyErrorMiddleware:
    """
    Catch unhandled exceptions for browser requests and return a safe message.
    Technical details are logged server-side only.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            return self.get_response(request)
        except Exception as exc:
            logger.exception(
                "Unhandled request error",
                extra={
                    "correlation_id": getattr(request, "correlation_id", None),
                    "path": request.path,
                },
            )
            message = friendly_error_message(exc, context="general")

            # Pick the right error format for each request type
            if request.path.startswith("/health-check"):
                return JsonResponse({"status": "error", "message": "unavailable"}, status=503)

            if request.headers.get("HX-Request"):
                return HttpResponse(
                    render(
                        request,
                        "core/partials/error_alert.html",
                        {"message": message},
                    ).content,
                    status=200,
                    content_type="text/html",
                )

            if request.headers.get("Accept", "").find("application/json") >= 0:
                return JsonResponse({"error": message}, status=500)

            return render(
                request,
                "500.html",
                {"message": message},
                status=500,
            )
