# ==========================================================================
# File : tracker/signals.py
# What : Gives every new login account a role row (Viewer by default).
#        initdb / add_user change the role afterwards.
# ==========================================================================

#-------------- Start Code for Create a role row for every user -----------------
from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import UserProfile


@receiver(post_save, sender=get_user_model())
def create_profile(sender, instance, created, **kwargs):
    """New user -> add a Viewer role row if it is missing."""
    if created:
        UserProfile.objects.get_or_create(user=instance)
#-------------- End of the code ------------------------------
