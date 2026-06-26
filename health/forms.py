from django import forms
from django.utils import timezone

from health.models import CrossSectorReferral, FollowUpAppointment


# Form to schedule a new follow-up session
class AppointmentForm(forms.ModelForm):
    class Meta:
        model = FollowUpAppointment
        fields = ["scheduled_at", "session_notes"]
        widgets = {
            "scheduled_at": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "session_notes": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["scheduled_at"].input_formats = ["%Y-%m-%dT%H:%M"]


# Form to mark a session as attended, missed, etc.
class AppointmentStatusForm(forms.Form):
    status = forms.ChoiceField(
        choices=FollowUpAppointment.Status.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    wellbeing_score = forms.IntegerField(
        min_value=1,
        max_value=5,
        required=False,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
        label="Wellbeing score (1–5, optional)",
    )


# Form to send a case to health or digital support
class ReferralForm(forms.Form):
    to_sector = forms.ChoiceField(
        choices=CrossSectorReferral.TargetSector.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Refer to",
    )
    reason = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        help_text="Why this referral is needed.",
    )
