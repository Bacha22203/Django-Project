"""Provision demo Teacher and Counselor accounts (Platform Admin runs this)."""

from django.core.management.base import BaseCommand

from accounts.models import User
from accounts.services import AccountService
from core.constants import Governorate, UserRole


# Management command: seed demo teacher and counselor accounts for presentations.
class Command(BaseCommand):
    help = "Create demo teacher and counselor accounts for oral defense demos."

    # Optional flag to pick which platform admin creates the accounts.
    def add_arguments(self, parser):
        parser.add_argument(
            "--admin-email",
            default=None,
            help="Email of existing Platform Admin (defaults to first superuser).",
        )

    # Find a platform admin, then create or update each demo account.
    def handle(self, *args, **options):
        admin_email = options["admin_email"]
        if admin_email:
            admin = User.objects.get(email=admin_email)
        else:
            admin = User.objects.filter(role=UserRole.PLATFORM_ADMIN).first()
            if not admin:
                admin = User.objects.filter(is_superuser=True).first()
        if not admin:
            self.stderr.write("No Platform Admin found. Run createsuperuser first.")
            return

        # Fixed list of demo users with known emails and passwords.
        demos = [
            {
                "email": "teacher@gmail.com",
                "password": "TeacherPass12345!",
                "role": UserRole.TEACHER,
                "governorate": Governorate.SIDI_BOUZID,
                "organization_name": "Lycée Sidi Bouzid",
                "first_name": "Amira",
                "last_name": "Ben Salah",
            },
            {
                "email": "teacher2@gmail.com",
                "password": "Teacher2Pass12345!",
                "role": UserRole.TEACHER,
                "governorate": Governorate.KASSERINE,
                "organization_name": "Lycée Kasserine Nord",
                "first_name": "Karim",
                "last_name": "Trabelsi",
            },
            {
                "email": "counselor@gmail.com",
                "password": "CounselorPass12345!",
                "role": UserRole.COUNSELOR,
                "governorate": Governorate.SIDI_BOUZID,
                "organization_name": "",
                "first_name": "Leila",
                "last_name": "Mansouri",
            },
        ]

        # Create new accounts or update existing ones with the demo data.
        for spec in demos:
            if User.objects.filter(email=spec["email"]).exists():
                user = User.objects.get(email=spec["email"])
                user.role = spec["role"]
                user.first_name = spec.get("first_name", "")
                user.last_name = spec.get("last_name", "")
                user.organization_name = spec.get("organization_name", "")
                if spec["governorate"]:
                    user.governorate = spec["governorate"]
                user.set_password(spec["password"])
                user.save()
                self.stdout.write(self.style.WARNING(f"Updated existing user: {spec['email']}"))
                continue

            AccountService.provision_user(
                created_by=admin,
                email=spec["email"],
                password=spec["password"],
                role=spec["role"],
                first_name=spec.get("first_name", ""),
                last_name=spec.get("last_name", ""),
                governorate=spec["governorate"] or None,
                organization_name=spec.get("organization_name", ""),
            )
            self.stdout.write(self.style.SUCCESS(f"Created {spec['role']}: {spec['email']}"))

        self.stdout.write("")
        self.stdout.write("Demo logins:")
        self.stdout.write("  Teacher 1 (Sidi Bouzid): teacher@gmail.com / TeacherPass12345!")
        self.stdout.write("  Teacher 2 (Kasserine):   teacher2@gmail.com / Teacher2Pass12345!")
        self.stdout.write("  Counselor:               counselor@gmail.com / CounselorPass12345!")
