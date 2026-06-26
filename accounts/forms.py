"""Authentication and admin provisioning forms."""

from django import forms
from django.contrib.auth.forms import AuthenticationForm

from accounts.models import User
from core.constants import Governorate, UserRole


# Login form: user types email and password instead of username.
class EmailAuthenticationForm(AuthenticationForm):
    """Login with email instead of username."""

    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "you@school.tn",
                "autocomplete": "email",
            }
        ),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "autocomplete": "current-password"}
        ),
    )


# Form for platform admin to create a new teacher or counselor account.
class ProvisionUserForm(forms.Form):
    """Platform Admin form to create Teacher or Counselor accounts."""

    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "form-control"}),
    )
    first_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    last_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    role = forms.ChoiceField(
        choices=[
            (UserRole.TEACHER, UserRole.TEACHER.label),
            (UserRole.COUNSELOR, UserRole.COUNSELOR.label),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    governorate = forms.ChoiceField(
        choices=[("", "— Select governorate —")] + list(Governorate.choices),
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    organization_name = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "School or center name"}
        ),
    )
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
        min_length=10,
    )
    password2 = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
    )

    # Check that the email is not already taken.
    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email already exists. Use a different email or "
                "reset the password for the existing account."
            )
        return email

    # Check passwords match and region is filled for teachers/counselors.
    def clean(self):
        cleaned = super().clean()
        if cleaned.get("password1") != cleaned.get("password2"):
            raise forms.ValidationError("Passwords do not match.")
        role = cleaned.get("role")
        if role in (UserRole.TEACHER, UserRole.COUNSELOR) and not cleaned.get("governorate"):
            raise forms.ValidationError(
                {"governorate": f"Governorate is required for {role} accounts."}
            )
        return cleaned


# Form for photo, display name, phone, and bio on the profile page.
class UserProfileForm(forms.ModelForm):
    """Profile settings for all roles."""

    remove_avatar = forms.BooleanField(
        required=False,
        label="Remove current photo",
    )

    class Meta:
        from accounts.models import UserProfile

        model = UserProfile
        fields = ["avatar", "display_name", "job_title", "phone", "bio"]
        widgets = {
            "display_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "How you appear in the header"}
            ),
            "job_title": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. School counselor"}
            ),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "bio": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "avatar": forms.FileInput(
                attrs={"class": "form-control", "accept": "image/png,image/jpeg,image/webp"}
            ),
        }


# Filter controls for the staff list (by role and region).
class StaffDirectoryFilterForm(forms.Form):
    """Platform Admin — filter teachers and counselors by region."""

    role = forms.ChoiceField(
        choices=[
            ("", "All roles"),
            (UserRole.TEACHER, UserRole.TEACHER.label),
            (UserRole.COUNSELOR, UserRole.COUNSELOR.label),
        ],
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    governorate = forms.ChoiceField(
        choices=[("", "All regions")] + list(Governorate.choices),
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )


# Form for name and school/organization on the profile page.
class UserAccountForm(forms.ModelForm):
    """Organization details tied to the user record."""

    class Meta:
        model = User  # noqa: F821 — defined above
        fields = ["first_name", "last_name", "organization_name"]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "organization_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "School, center, or NGO"}
            ),
        }
