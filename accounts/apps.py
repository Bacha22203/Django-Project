from django.apps import AppConfig


# Tells Django this app handles user accounts and login.
class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'
