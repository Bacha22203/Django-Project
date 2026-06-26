from decimal import Decimal



from django import forms



from cases.models import CaseStatus, RiskLevel, RiskPolicy

from core.constants import Governorate

from core.intake_validation import validate_pseudonym_anonymous





# Form for teachers to record a new student case

class CaseIntakeForm(forms.Form):

    def __init__(self, *args, actor=None, **kwargs):

        super().__init__(*args, **kwargs)

        self.actor = actor

        self.locked_governorate_label = ""

        # Teachers can only submit cases in their own region

        if actor and actor.is_teacher and actor.governorate:

            gov_label = dict(Governorate.choices).get(actor.governorate, actor.governorate)

            self.fields["governorate"] = forms.CharField(

                initial=actor.governorate,

                widget=forms.HiddenInput(),

            )

            self.locked_governorate_label = gov_label



    # Student identity — code only, not a real name

    pseudonym = forms.CharField(

        max_length=64,

        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. STU-SID-048"}),

        help_text="Anonymized code only (e.g. STU-SID-048) — not a real name.",

    )



    def clean_pseudonym(self):

        try:

            return validate_pseudonym_anonymous(self.cleaned_data["pseudonym"])

        except ValueError as exc:

            raise forms.ValidationError(str(exc)) from exc



    age = forms.IntegerField(

        min_value=10,

        max_value=18,

        widget=forms.NumberInput(attrs={"class": "form-control"}),

    )

    governorate = forms.ChoiceField(

        choices=Governorate.choices,

        widget=forms.Select(attrs={"class": "form-select"}),

    )

    school_name = forms.CharField(

        max_length=200,

        widget=forms.TextInput(attrs={"class": "form-control"}),

    )



    # School engagement data used for risk scoring

    attendance_rate = forms.DecimalField(

        min_value=Decimal("0"),

        max_value=Decimal("100"),

        decimal_places=2,

        label="Attendance rate (%)",

        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),

    )

    grade_trend = forms.ChoiceField(

        choices=[

            ("improving", "Improving"),

            ("stable", "Stable"),

            ("declining", "Declining"),

        ],

        widget=forms.Select(attrs={"class": "form-select"}),

    )

    missed_days_last_term = forms.IntegerField(

        min_value=0,

        widget=forms.NumberInput(attrs={"class": "form-control"}),

    )

    behavior_notes = forms.CharField(

        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),

        help_text="Brief notes on attendance or behaviour at school.",

    )

    support_sessions_count = forms.IntegerField(

        min_value=0,

        required=False,

        initial=0,

        widget=forms.NumberInput(attrs={"class": "form-control"}),

    )



    def clean(self):

        cleaned = super().clean()

        if cleaned.get("support_sessions_count") is None:

            cleaned["support_sessions_count"] = 0

        return cleaned





# Filters on the case list page

class CaseFilterForm(forms.Form):

    status = forms.ChoiceField(

        required=False,

        choices=[("", "All statuses")] + list(CaseStatus.choices),

        widget=forms.Select(attrs={"class": "form-select"}),

    )

    risk_level = forms.ChoiceField(

        required=False,

        choices=[("", "All risk levels")] + list(RiskLevel.choices),

        widget=forms.Select(attrs={"class": "form-select"}),

    )

    governorate = forms.ChoiceField(

        required=False,

        choices=[("", "All governorates")] + list(Governorate.choices),

        widget=forms.Select(attrs={"class": "form-select"}),

    )





# Move a case to a new workflow status

class StatusTransitionForm(forms.Form):

    to_status = forms.ChoiceField(

        choices=CaseStatus.choices,

        widget=forms.Select(attrs={"class": "form-select"}),

    )

    reason = forms.CharField(

        required=False,

        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),

    )





# Add a support plan to a case

class InterventionForm(forms.Form):

    title = forms.CharField(max_length=200, widget=forms.TextInput(attrs={"class": "form-control"}))

    explanation = forms.CharField(

        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),

        help_text="Describe why this step is recommended.",

    )

    priority_order = forms.IntegerField(min_value=1, initial=1, widget=forms.NumberInput(attrs={"class": "form-control"}))





# Edit the score thresholds for low / medium / high risk

class RiskPolicyForm(forms.ModelForm):

    class Meta:

        model = RiskPolicy

        fields = ["name", "medium_threshold", "high_threshold", "is_active"]

        labels = {

            "name": "Policy name",

            "medium_threshold": "Moderate concern — from score",

            "high_threshold": "High concern — from score",

            "is_active": "Use these thresholds for new cases",

        }

        widgets = {

            "name": forms.TextInput(attrs={"class": "form-control"}),

            "medium_threshold": forms.NumberInput(

                attrs={"class": "form-control", "min": 0, "max": 100}

            ),

            "high_threshold": forms.NumberInput(

                attrs={"class": "form-control", "min": 0, "max": 100}

            ),

            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),

        }



    def clean(self):

        cleaned = super().clean()

        medium = cleaned.get("medium_threshold")

        high = cleaned.get("high_threshold")

        if medium is not None and high is not None and high <= medium:

            raise forms.ValidationError(

                "High concern threshold must be higher than moderate concern threshold."

            )

        return cleaned





# Upload a CSV file of school records

class CsvImportForm(forms.Form):

    file = forms.FileField(

        label="CSV file",

        widget=forms.FileInput(attrs={"class": "form-control", "accept": ".csv"}),

        error_messages={"required": "Please choose a CSV file to upload."},

    )





# Search filters on the activity log page

class ActivitySearchForm(forms.Form):

    case_code = forms.CharField(

        required=False,

        label="Case reference",

        widget=forms.TextInput(

            attrs={"class": "form-control", "placeholder": "e.g. YTH-KAS-0004"}

        ),

    )

    pseudonym = forms.CharField(

        required=False,

        label="Student code",

        widget=forms.TextInput(

            attrs={"class": "form-control", "placeholder": "e.g. STU-KAS-012"}

        ),

    )

    date_from = forms.DateField(

        required=False,

        label="From date",

        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),

    )

    date_to = forms.DateField(

        required=False,

        label="To date",

        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),

    )

    event_type = forms.ChoiceField(

        required=False,

        label="Event type",

        choices=[("", "All event types")],

        widget=forms.Select(attrs={"class": "form-select"}),

    )



    def __init__(self, *args, **kwargs):

        from cases.models import CaseEvent



        super().__init__(*args, **kwargs)

        self.fields["event_type"].choices = [("", "All event types")] + list(

            CaseEvent.EventType.choices

        )

