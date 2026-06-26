from django.apps import AppConfig


# Django app setup for core (dashboard, middleware, shared tools)
class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
