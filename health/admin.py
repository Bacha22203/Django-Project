from django.contrib import admin

from health.models import CrossSectorReferral, FollowUpAppointment


# Admin screens for health data
@admin.register(FollowUpAppointment)
class FollowUpAppointmentAdmin(admin.ModelAdmin):
    list_display = ("case", "scheduled_at", "status", "reminder_sent", "created_by")
    list_filter = ("status", "reminder_sent")


@admin.register(CrossSectorReferral)
class CrossSectorReferralAdmin(admin.ModelAdmin):
    list_display = ("case", "to_sector", "status", "created_at")
