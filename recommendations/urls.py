from django.urls import path

from recommendations import views

app_name = "recommendations"

# Counselor AI recommendation routes
urlpatterns = [
    path(
        "generate/<slug:case_code>/",
        views.generate_recommendation,
        name="generate",
    ),
    path(
        "<int:recommendation_id>/approve/",
        views.approve_recommendation_view,
        name="approve",
    ),
    path(
        "<int:recommendation_id>/reject/",
        views.reject_recommendation_view,
        name="reject",
    ),
    path("sources/", views.source_document, name="source"),
]
