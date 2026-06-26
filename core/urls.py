from django.urls import path

from core import views

app_name = "core"

# Main site pages: dashboard, insights, health check
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("insights/", views.platform_insights, name="insights"),
    path("insights/export/pdf/", views.export_platform_pdf, name="export_platform_pdf"),
    path("health/", views.health_check, name="health"),
]
