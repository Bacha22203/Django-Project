"""Scenario 2 — health follow-up and cross-sector referrals."""

from django.conf import settings
from django.db import models
from django.utils import timezone

from cases.models import YouthCase


# A scheduled counselling or health session for a youth case
class FollowUpAppointment(models.Model):
    """Counselling or health follow-up session (synthetic records)."""

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        ATTENDED = "attended", "Attended"
        MISSED = "missed", "Missed"
        RESCHEDULED = "rescheduled", "Rescheduled"

    case = models.ForeignKey(
        YouthCase,
        on_delete=models.CASCADE,
        related_name="appointments",
    )
    scheduled_at = models.DateTimeField(db_index=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.SCHEDULED,
        db_index=True,
    )
    wellbeing_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Optional 1–5 check-in after session.",
    )
    session_notes = models.TextField(blank=True)
    reminder_sent = models.BooleanField(default=False)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="appointments_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_at"]
        indexes = [
            models.Index(fields=["status", "scheduled_at"]),
            models.Index(fields=["case", "status"]),
        ]

    @property
    def is_overdue(self):
        return (
            self.status == self.Status.SCHEDULED
            and self.scheduled_at < timezone.now()
        )

    def __str__(self):
        return f"{self.case.case_code} — {self.scheduled_at:%Y-%m-%d}"


# Handoff from school to another support sector
class CrossSectorReferral(models.Model):
    """School → health / digital support handoff."""

    class TargetSector(models.TextChoices):
        HEALTH = "health", "Health & counselling"
        DIGITAL = "digital", "Digital wellbeing support"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        COMPLETED = "completed", "Completed"

    case = models.ForeignKey(
        YouthCase,
        on_delete=models.CASCADE,
        related_name="referrals",
    )
    from_sector = models.CharField(max_length=32, default="school")
    to_sector = models.CharField(max_length=16, choices=TargetSector.choices)
    reason = models.TextField()
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="referrals_created",
    )
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="referrals_accepted",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.case.case_code} → {self.get_to_sector_display()}"
