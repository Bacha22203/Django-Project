"""Reset a user password by email (works with our email-based User model)."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

User = get_user_model()


# Management command: set a new password for a user by email.
class Command(BaseCommand):
    help = "Set a new password for a user identified by email address."

    # Email is required; password can be passed or typed at the prompt.
    def add_arguments(self, parser):
        parser.add_argument("email", type=str, help="User email address")
        parser.add_argument(
            "--password",
            type=str,
            help="New password (if omitted, you will be prompted)",
        )

    # Look up the user, validate the new password, then save it.
    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            raise CommandError(f"No user with email '{email}' in the database.")

        password = options.get("password")
        if not password:
            password = self.get_pass("New password: ")
            password2 = self.get_pass("New password (again): ")
            if password != password2:
                raise CommandError("Passwords do not match.")

        try:
            validate_password(password, user)
        except ValidationError as exc:
            raise CommandError("\n".join(exc.messages))

        user.set_password(password)
        user.save()
        self.stdout.write(
            self.style.SUCCESS(f"Password updated for {user.email} ({user.get_role_display()})")
        )
