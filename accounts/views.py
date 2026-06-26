"""Authentication and user provisioning views (Track B)."""

import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views import View

from accounts.decorators import platform_admin_required
from accounts.forms import (
    EmailAuthenticationForm,
    ProvisionUserForm,
    StaffDirectoryFilterForm,
    UserAccountForm,
    UserProfileForm,
)
from accounts.models import User, UserProfile
from core.constants import Governorate, UserRole
from accounts.services import AccountService
from core.middleware import add_no_store_headers
from core.user_messages import friendly_error_message
from governance.models import AuditLog
from governance.services import AuditService

logger = logging.getLogger("hope_youth")


# Login page: email and password, with audit logging on success or failure.
class EmailLoginView(LoginView):
    """Email + password login. No public registration."""

    template_name = "accounts/login.html"
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True

    # Log a successful login to the audit trail.
    def form_valid(self, form):
        response = super().form_valid(form)
        user = self.request.user
        AuditService.log(
            actor=user,
            action="login",
            target_type="session",
            target_id=str(user.pk),
            result=AuditLog.Result.SUCCESS,
            correlation_id=getattr(self.request, "correlation_id", None),
            ip_address=_client_ip(self.request),
        )
        logger.info(
            "User logged in",
            extra={
                "correlation_id": getattr(self.request, "correlation_id", None),
                "user_id": user.pk,
                "user_role": user.role,
                "action": "login",
                "result": "success",
            },
        )
        return response

    # Log a failed login attempt (wrong email or password).
    def form_invalid(self, form):
        AuditService.log(
            actor=None,
            action="login",
            target_type="session",
            result=AuditLog.Result.FAILURE,
            reason="Invalid credentials",
            correlation_id=getattr(self.request, "correlation_id", None),
            ip_address=_client_ip(self.request),
        )
        return super().form_invalid(form)

    # Show a warning when the user was logged out due to inactivity.
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.GET.get("session") == "expired":
            messages.warning(
                self.request,
                "Your session expired after 30 minutes of inactivity. Please sign in again.",
            )
        return ctx


# Log out and send the user back to the login page.
class EmailLogoutView(LogoutView):
    next_page = reverse_lazy("accounts:login")

    # Log the logout before ending the session.
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            AuditService.log(
                actor=request.user,
                action="logout",
                target_type="session",
                target_id=str(request.user.pk),
                result=AuditLog.Result.SUCCESS,
                correlation_id=getattr(request, "correlation_id", None),
                ip_address=_client_ip(request),
            )
        response = super().dispatch(request, *args, **kwargs)
        return add_no_store_headers(response)


# Platform admin page to create a new teacher or counselor account.
@platform_admin_required
def provision_user(request):
    """Platform Admin creates Teacher or Counselor accounts."""
    if request.method == "POST":
        form = ProvisionUserForm(request.POST)
        if form.is_valid():
            try:
                user = AccountService.provision_user(
                    created_by=request.user,
                    email=form.cleaned_data["email"],
                    password=form.cleaned_data["password1"],
                    role=form.cleaned_data["role"],
                    first_name=form.cleaned_data.get("first_name", ""),
                    last_name=form.cleaned_data.get("last_name", ""),
                    governorate=form.cleaned_data.get("governorate", ""),
                    organization_name=form.cleaned_data.get("organization_name", ""),
                    correlation_id=getattr(request, "correlation_id", None),
                )
                messages.success(
                    request,
                    f"Account created for {user.email} ({user.get_role_display()}).",
                )
                return redirect("accounts:provision_user")
            except IntegrityError:
                messages.error(
                    request,
                    "An account with this email already exists. Choose a different email.",
                )
            except (PermissionError, ValueError) as exc:
                messages.error(
                    request,
                    friendly_error_message(exc, context="provision_user"),
                )
    else:
        form = ProvisionUserForm()

    return render(
        request,
        "accounts/provision_user.html",
        {"form": form},
    )


# Platform admin page listing all teachers and counselors, grouped by region.
@platform_admin_required
def staff_directory(request):
    """List teachers and counselors with region and role filters."""
    form = StaffDirectoryFilterForm(request.GET or None)
    qs = User.objects.filter(
        role__in=[UserRole.TEACHER, UserRole.COUNSELOR],
        is_active=True,
    ).order_by("governorate", "role", "email")

    # Apply role and region filters from the query string.
    if form.is_valid():
        if form.cleaned_data.get("role"):
            qs = qs.filter(role=form.cleaned_data["role"])
        if form.cleaned_data.get("governorate"):
            qs = qs.filter(governorate=form.cleaned_data["governorate"])

    staff_list = list(qs)
    # Group staff members under their region label for the template.
    by_region: dict[str, list] = {}
    for member in staff_list:
        label = (
            dict(Governorate.choices).get(member.governorate, member.governorate)
            if member.governorate
            else "No region assigned"
        )
        by_region.setdefault(label, []).append(member)

    return render(
        request,
        "accounts/staff_directory.html",
        {
            "form": form,
            "staff_list": staff_list,
            "staff_by_region": sorted(by_region.items()),
            "staff_total": len(staff_list),
        },
    )


# Profile page: any logged-in user can update photo, name, and organization.
@login_required
def profile(request):
    """All roles — avatar, display name, organization."""
    profile_obj, _ = UserProfile.objects.get_or_create(user=request.user)
    profile_form = UserProfileForm(
        request.POST or None,
        request.FILES or None,
        instance=profile_obj,
    )
    account_form = UserAccountForm(request.POST or None, instance=request.user)

    if request.method == "POST":
        action = request.POST.get("profile_action", "save")
        if action == "save" and profile_form.is_valid() and account_form.is_valid():
            account_form.save()
            if profile_form.cleaned_data.get("remove_avatar") and profile_obj.avatar:
                profile_obj.avatar.delete(save=False)
            profile = profile_form.save(commit=False)
            if profile_form.cleaned_data.get("remove_avatar") and not profile_form.cleaned_data.get("avatar"):
                profile.avatar = None
            profile.save()
            messages.success(request, "Profile updated.")
            return redirect("accounts:profile")

    return render(
        request,
        "accounts/profile.html",
        {
            "profile": profile_obj,
            "profile_form": profile_form,
            "account_form": account_form,
        },
    )


# Block self-registration — users must be created by a platform admin.
class NoPublicSignupView(View):
    """Explicitly block public registration attempts."""

    def get(self, request):
        AuditService.log(
            actor=request.user if request.user.is_authenticated else None,
            action="public_signup_blocked",
            target_type="registration",
            result=AuditLog.Result.BLOCKED,
            reason="Public registration is disabled; contact Platform Admin.",
            correlation_id=getattr(request, "correlation_id", None),
            ip_address=_client_ip(request),
        )
        messages.info(
            request,
            "Self-registration is not available. Your Platform Admin must create your account.",
        )
        return redirect("accounts:login")


# Read the visitor's IP address from the request (works behind a proxy too).
def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
