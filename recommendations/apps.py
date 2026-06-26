from django.apps import AppConfig


# Django app config for the recommendations module
class RecommendationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "recommendations"
    verbose_name = "AI recommendations"
