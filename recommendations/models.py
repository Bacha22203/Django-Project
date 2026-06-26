"""Persisted AI recommendation drafts and supervisor decisions."""



from django.conf import settings

from django.db import models



from cases.models import YouthCase





class InterventionRecommendation(models.Model):

    """AI-generated draft; official only after counselor approval."""



    # Possible states for a recommendation draft

    class Status(models.TextChoices):

        DRAFT = "draft", "Draft — awaiting review"

        APPROVED = "approved", "Approved"

        REJECTED = "rejected", "Rejected"



    # Where the draft came from (AI or backup rules)

    class Source(models.TextChoices):

        LLM = "llm", "Generated draft"

        FALLBACK = "fallback", "Backup draft"



    case = models.ForeignKey(

        YouthCase,

        on_delete=models.CASCADE,

        related_name="ai_recommendations",

    )

    status = models.CharField(

        max_length=16,

        choices=Status.choices,

        default=Status.DRAFT,

        db_index=True,

    )

    source = models.CharField(max_length=16, choices=Source.choices)

    payload = models.JSONField(help_text="Validated RecommendationPayload JSON.")

    retrieval_snapshot = models.JSONField(

        default=list,

        blank=True,

        help_text="Chunks sent to the LLM for audit.",

    )

    generated_by = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.PROTECT,

        related_name="recommendations_generated",

    )

    reviewed_by = models.ForeignKey(

        settings.AUTH_USER_MODEL,

        on_delete=models.SET_NULL,

        null=True,

        blank=True,

        related_name="recommendations_reviewed",

    )

    reviewer_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    reviewed_at = models.DateTimeField(null=True, blank=True)



    class Meta:

        ordering = ["-created_at"]



    def __str__(self):

        return f"AI recommendation — {self.case.case_code} ({self.status})"



    def counselor_source_label(self) -> str:

        if self.source == self.Source.LLM:

            return f"Generated with {settings.AI_ASSISTANT_DISPLAY_NAME}"

        return "Backup draft"

