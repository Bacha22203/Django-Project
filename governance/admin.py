from django.contrib import admin

from governance.models import AuditLog


# Read-only admin view for audit history
@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "timestamp",
        "action",
        "actor_email",
        "actor_role",
        "result",
        "target_type",
        "target_id",
    )
    list_filter = ("action", "result", "actor_role")
    search_fields = ("actor_email", "action", "target_id", "correlation_id")
    readonly_fields = [f.name for f in AuditLog._meta.fields]
    date_hierarchy = "timestamp"

    # Audit logs cannot be edited or deleted from admin
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
