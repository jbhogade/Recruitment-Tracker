# ==========================================================================
# File : tracker/management/commands/add_user.py
# What : Create a login account for the HR team, or change the role of one.
# Use  : python manage.py add_user priya --role HR
#        (the password is asked on the screen; or pass --password)
# ==========================================================================

#-------------- Start Code for Command -----------------
import getpass

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from tracker.models import UserProfile


class Command(BaseCommand):
    help = "Create a login account with a role (Admin, HR or Viewer)."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--role", default=UserProfile.ROLE_VIEWER,
                            choices=[UserProfile.ROLE_ADMIN, UserProfile.ROLE_HR, UserProfile.ROLE_VIEWER])
        parser.add_argument("--password", default="", help="Password (asked on screen when omitted).")

    def handle(self, *args, **options):
        username = options["username"].strip()
        if not username:
            raise CommandError("Type a username.")
        password = options["password"]
        if not password:
            password = getpass.getpass("Password: ")
            again = getpass.getpass("Password again: ")
            if password != again:
                raise CommandError("The two passwords are different.")

        with transaction.atomic():
            user, created = get_user_model().objects.get_or_create(username=username)
            user.set_password(password)
            user.save()
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = options["role"]
            profile.save()

        action = "created" if created else "updated"
        self.stdout.write(self.style.SUCCESS(f"Login {action}: {username} ({options['role']})"))
#-------------- End of the code ------------------------------
