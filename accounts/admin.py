from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from accounts.models import User


# Django admin screen for managing user accounts (email login, roles, regions).
@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("email",)
    list_display = (
        "email",
        "first_name",
        "last_name",
        "role",
        "governorate",
        "is_active",
        "date_joined",
    )
    list_filter = ("role", "governorate", "is_active")
    search_fields = ("email", "first_name", "last_name", "organization_name")

    # Form sections shown when editing an existing user.
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Profile",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "role",
                    "governorate",
                    "organization_name",
                )
            },
        ),
        (
            "Permissions",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
    )
    # Form fields shown when creating a new user in admin.
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "password1",
                    "password2",
                    "role",
                    "governorate",
                    "organization_name",
                ),
            },
        ),
    )

    filter_horizontal = ("groups", "user_permissions")
