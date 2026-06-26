"""Custom user model with role-based access (Track B)."""

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

from core.constants import Governorate, UserRole


# Helper class: creates users in the database using email (not username).
class UserManager(BaseUserManager):
    """Email-based user creation."""

    # Create a normal user (teacher, counselor, etc.) with a hashed password.
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    # Create an admin user with staff and superuser flags turned on.
    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", UserRole.PLATFORM_ADMIN)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)


# Main login account. Each person has one role and logs in with email.
class User(AbstractUser):
    """
    Platform user with exactly one operational role.

    Business rule: no public self-registration.
    Teachers and Counselors are provisioned only by Platform Admin.
    """

    # We use email for login, not a username.
    username = None
    email = models.EmailField("email address", unique=True)

    # Role and region decide what the user can see and do in the app.
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.TEACHER,
    )
    governorate = models.CharField(
        max_length=32,
        choices=Governorate.choices,
        blank=True,
        help_text="Primary work region (required for Teachers; optional for others).",
    )
    organization_name = models.CharField(
        max_length=200,
        blank=True,
        help_text="School, center, or NGO name.",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        ordering = ["email"]
        # Extra permissions used by the admin and governance features.
        permissions = [
            ("provision_users", "Can create and manage Teacher and Counselor accounts"),
            ("view_audit_logs", "Can view governance audit logs"),
        ]

    def __str__(self):
        return f"{self.email} ({self.get_role_display()})"

    # Quick yes/no checks used in views and templates.
    @property
    def is_teacher(self):
        return self.role == UserRole.TEACHER

    @property
    def is_counselor(self):
        return self.role == UserRole.COUNSELOR

    @property
    def is_platform_admin(self):
        return self.role == UserRole.PLATFORM_ADMIN

    # Pick the best name to show: real name, profile name, or email.
    def get_full_name(self):
        name = super().get_full_name()
        if name.strip():
            return name.strip()
        profile = getattr(self, "profile", None)
        if profile and profile.display_name:
            return profile.display_name
        return self.email

    # Short label for the navbar (display name or part before @ in email).
    def get_short_label(self):
        """Header label — display name or email local part."""
        profile = getattr(self, "profile", None)
        if profile and profile.display_name:
            return profile.display_name
        return self.email.split("@")[0]


# Extra personal info linked one-to-one with each User (photo, bio, etc.).
class UserProfile(models.Model):
    """Optional profile details and avatar (all roles)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )

    # Optional fields the user can fill in on their profile page.
    avatar = models.ImageField(
        upload_to="avatars/%Y/%m/",
        blank=True,
        null=True,
        help_text="Profile photo shown in the header (optional).",
    )
    display_name = models.CharField(
        max_length=80,
        blank=True,
        help_text="Name shown in the header instead of your email.",
    )
    job_title = models.CharField(
        max_length=120,
        blank=True,
        help_text="e.g. School teacher, Youth counselor",
    )
    phone = models.CharField(max_length=32, blank=True)
    bio = models.TextField(
        max_length=500,
        blank=True,
        help_text="Short professional bio (visible on your profile only).",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "user profile"
        verbose_name_plural = "user profiles"

    def __str__(self):
        return f"Profile — {self.user.email}"

    # Two letters for the avatar circle when there is no photo.
    @property
    def initials(self) -> str:
        if self.display_name:
            parts = self.display_name.split()
            if len(parts) >= 2:
                return (parts[0][0] + parts[-1][0]).upper()
            return self.display_name[:2].upper()
        email = self.user.email
        return email[:2].upper()

    def has_avatar(self) -> bool:
        return bool(self.avatar)
