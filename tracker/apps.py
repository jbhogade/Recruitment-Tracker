# File : tracker/apps.py - registers the "tracker" app with Django.
#-------------- Start Code for App registration -----------------
from django.apps import AppConfig


class TrackerConfig(AppConfig):
    name = "tracker"
    verbose_name = "Recruitment Tracker"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        """Connect the signal that gives every login account a role row."""
        from importlib import import_module
        import_module("tracker.signals")
#-------------- End of the code ------------------------------
