"""Core domain models: youth cases, education signals, risk, interventions."""



from django.conf import settings

from django.db import models



from core.constants import Governorate





# Workflow steps a case can be in

class CaseStatus(models.TextChoices):

    NEW = "new", "New"

    IN_REVIEW = "in_review", "In review"

    INTERVENTION = "intervention", "Intervention"

    REFERRAL = "referral", "Cross-sector referral"

    FOLLOW_UP = "follow_up", "Follow-up"

    CLOSED = "closed", "Closed"





# How serious the risk score is (low, medium, or high)

class RiskLevel(models.TextChoices):

    LOW = "low", "Low concern"

    MEDIUM = "medium", "Moderate concern"

    HIGH = "high", "High concern"





class RiskPolicy(models.Model):

    """Configurable thresholds — editable by Counselor (supervisor role) only."""



    name = models.CharField(max_length=100, default="Default education early-warning")

    # Score cutoffs that map a number to low / medium / high concern

    medium_threshold = models.PositiveSmallIntegerField(

        default=50,

        help_text="Risk score at or above this value = moderate concern.",

    )

    high_threshold = models.PositiveSmallIntegerField(

        default=70,

        help_text="Risk score at or above this value = high concern.",

    )

    is_active = models.BooleanField(default=True)

    updated_by = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.SET_NULL,

        null=True,

        blank=True,

        related_name="risk_policies_updated",

    )

    updated_at = models.DateTimeField(auto_now=True)



    class Meta:

        ordering = ["-updated_at"]



    def __str__(self):

        return f"{self.name} (medium≥{self.medium_threshold}, high≥{self.high_threshold})"





class YouthCase(models.Model):

    """

    Synthetic youth support case (no real personal data).

    Pseudonym code only — e.g. YTH-KAS-001.

    """



    # Anonymous identity and school location

    case_code = models.CharField(max_length=32, unique=True, db_index=True)

    pseudonym = models.CharField(

        max_length=64,

        help_text="Synthetic identifier only (not a real name).",

    )

    age = models.PositiveSmallIntegerField()

    governorate = models.CharField(max_length=32, choices=Governorate.choices, db_index=True)

    school_name = models.CharField(max_length=200, blank=True)



    # Current workflow step and computed risk

    status = models.CharField(

        max_length=20,

        choices=CaseStatus.choices,

        default=CaseStatus.NEW,

        db_index=True,

    )

    risk_level = models.CharField(

        max_length=10,

        choices=RiskLevel.choices,

        default=RiskLevel.LOW,

        db_index=True,

    )

    risk_score = models.PositiveSmallIntegerField(

        default=0,

        help_text="Rule-based disengagement risk score (0–100). Higher = more concern.",

    )

    risk_explanation = models.TextField(

        blank=True,

        help_text="Human-readable explanation of risk indicators (facts, not labels).",

    )



    # Who opened the case and who is working on it

    created_by = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.PROTECT,

        related_name="cases_created",

    )

    assigned_counselor = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.SET_NULL,

        null=True,

        blank=True,

        related_name="cases_assigned",

    )



    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    updated_at = models.DateTimeField(auto_now=True)



    class Meta:

        ordering = ["-updated_at"]

        indexes = [

            models.Index(fields=["status", "risk_level"]),

            models.Index(fields=["governorate", "status"]),

        ]

        verbose_name_plural = "youth cases"



    def __str__(self):

        return f"{self.case_code} ({self.get_status_display()})"





class EducationSnapshot(models.Model):

    """Scenario 1 — school engagement data (synthetic)."""



    case = models.OneToOneField(

        YouthCase,

        on_delete=models.CASCADE,

        related_name="education",

    )

    # Attendance and grades from school records

    attendance_rate = models.DecimalField(

        max_digits=5,

        decimal_places=2,

        help_text="Percentage 0–100.",

    )

    grade_trend = models.CharField(

        max_length=16,

        choices=[

            ("improving", "Improving"),

            ("stable", "Stable"),

            ("declining", "Declining"),

        ],

    )

    missed_days_last_term = models.PositiveSmallIntegerField(default=0)

    behavior_notes = models.TextField(

        blank=True,

        help_text="Observable school behaviors (non-stigmatizing language).",

    )

    support_sessions_count = models.PositiveSmallIntegerField(

        default=0,

        help_text="Prior support sessions this academic year.",

    )



    def __str__(self):

        return f"Education data for {self.case.case_code}"





class Intervention(models.Model):

    """Planned support action with mandatory explanation (Scenario 1)."""



    case = models.ForeignKey(

        YouthCase,

        on_delete=models.CASCADE,

        related_name="interventions",

    )

    title = models.CharField(max_length=200)

    explanation = models.TextField(

        help_text="Why this intervention is recommended (transparent, evidence-based).",

    )

    priority_order = models.PositiveSmallIntegerField(default=1)

    created_by = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.PROTECT,

        related_name="interventions_created",

    )

    created_at = models.DateTimeField(auto_now_add=True)



    class Meta:

        ordering = ["priority_order", "-created_at"]



    def __str__(self):

        return f"{self.title} ({self.case.case_code})"





class CaseEvent(models.Model):

    """Auditable timeline entry for case detail view."""



    # Types of things that can appear on the case timeline

    class EventType(models.TextChoices):

        INTAKE = "intake", "Intake recorded"

        ASSESSMENT = "assessment", "Risk assessment"

        STATUS_CHANGE = "status_change", "Status change"

        INTERVENTION = "intervention", "Intervention added"

        REFERRAL = "referral", "Cross-sector referral"

        HEALTH_SESSION = "health_session", "Health follow-up"

        REMINDER = "reminder", "Reminder sent"

        DIGITAL_CHECK = "digital_check", "Digital wellbeing check"

        NOTE = "note", "Case note"

        IMPORT = "import", "Data import"



    case = models.ForeignKey(

        YouthCase,

        on_delete=models.CASCADE,

        related_name="events",

    )

    event_type = models.CharField(max_length=20, choices=EventType.choices)

    description = models.TextField()

    actor = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.SET_NULL,

        null=True,

        related_name="case_events",

    )

    actor_role = models.CharField(max_length=20, blank=True)

    metadata = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)



    class Meta:

        ordering = ["created_at"]



    def __str__(self):

        return f"{self.case.case_code} — {self.event_type}"

