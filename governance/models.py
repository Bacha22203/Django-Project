"""Governance layer: audit logs for accountability (Tracks B & D)."""

from django.conf import settings
from django.db import models


# Record of who did what, when, and whether it succeeded
class AuditLog(models.Model):
    """
    Immutable audit record for security-sensitive actions.

    Required fields per exam spec: user role, timestamp, case id (when applicable),
    action result, and policy reason when blocked.
    """

    class Result(models.TextChoices):
        SUCCESS = "success", "Success"
        FAILURE = "failure", "Failure"
        BLOCKED = "blocked", "Blocked"

    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="audit_entries",
    )
    actor_role = models.CharField(max_length=20, blank=True)
    actor_email = models.EmailField(blank=True)

    action = models.CharField(max_length=64, db_index=True)
    target_type = models.CharField(max_length=32, blank=True)
    target_id = models.CharField(max_length=64, blank=True, db_index=True)

    result = models.CharField(max_length=16, choices=Result.choices)
    reason = models.TextField(
        blank=True,
        help_text="Validation or policy reason when blocked or failed.",
    )
    detail = models.JSONField(default=dict, blank=True)
    correlation_id = models.CharField(max_length=64, blank=True, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["action", "result"]),
            models.Index(fields=["actor", "timestamp"]),
        ]

    def __str__(self):
        return f"{self.action} — {self.result} @ {self.timestamp}"
