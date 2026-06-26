from django.contrib import admin

from cases.models import CaseEvent, EducationSnapshot, Intervention, RiskPolicy, YouthCase


# School data shown inside the case edit page
class EducationInline(admin.StackedInline):
    model = EducationSnapshot
    extra = 0


# Timeline events shown inside the case edit page
class CaseEventInline(admin.TabularInline):
    model = CaseEvent
    extra = 0
    readonly_fields = ("created_at",)


@admin.register(YouthCase)
class YouthCaseAdmin(admin.ModelAdmin):
    list_display = (
        "case_code",
        "pseudonym",
        "governorate",
        "status",
        "risk_level",
        "risk_score",
        "created_at",
    )
    list_filter = ("status", "risk_level", "governorate")
    search_fields = ("case_code", "pseudonym", "school_name")
    inlines = [EducationInline, CaseEventInline]


# Score thresholds that set low, medium, or high risk
@admin.register(RiskPolicy)
class RiskPolicyAdmin(admin.ModelAdmin):
    list_display = ("name", "medium_threshold", "high_threshold", "is_active", "updated_at")


# Support plans linked to a case
@admin.register(Intervention)
class InterventionAdmin(admin.ModelAdmin):
    list_display = ("title", "case", "priority_order", "created_by", "created_at")
