from django.apps import AppConfig


class Config(AppConfig):
    name = "apps.marketing"
    label = "marketing"
    default_auto_field = "django.db.models.BigAutoField"
