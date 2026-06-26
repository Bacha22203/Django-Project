import pytest
from decimal import Decimal

from accounts.models import User
from cases.models import CaseStatus, YouthCase
from cases.services import CaseService, ImportService, ImportValidationError
from core.constants import Governorate, UserRole


@pytest.mark.django_db
class TestRiskEngine:
    def test_high_risk_from_low_attendance(self, teacher):
        case = CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="Synth-01",
            age=14,
            governorate=Governorate.KASSERINE,
            school_name="Test School",
            attendance_rate=Decimal("55"),
            grade_trend="declining",
            missed_days_last_term=20,
            behavior_notes="withdrawn and often absent",
        )
        assert case.risk_level == "high"
        assert case.risk_score >= 70
        assert "Attendance" in case.risk_explanation


@pytest.mark.django_db
class TestCsvImport:
    VALID_CSV = (
        "pseudonym,age,governorate,school_name,attendance_rate,grade_trend,"
        "missed_days_last_term,behavior_notes\n"
        "CSV-Student-1,15,kasserine,Test Lycée,60.0,declining,12,absent often\n"
    ).encode("utf-8")

    MALFORMED_CSV = b"wrong_column,only\nvalue1\n"

    def test_valid_import(self, teacher):
        result = ImportService.import_education_csv(actor=teacher, file_content=self.VALID_CSV)
        assert result["created"] == 1
        assert YouthCase.objects.filter(pseudonym="CSV-Student-1").exists()

    def test_malformed_csv_raises(self, teacher):
        with pytest.raises(ImportValidationError, match="invalid format"):
            ImportService.import_education_csv(actor=teacher, file_content=self.MALFORMED_CSV)

    def test_malformed_csv_audited_with_technical_detail(self, teacher):
        from governance.models import AuditLog

        with pytest.raises(ImportValidationError):
            ImportService.import_education_csv(actor=teacher, file_content=self.MALFORMED_CSV)
        log = AuditLog.objects.filter(action="csv_import_failed").latest("timestamp")
        assert "Missing required columns" in log.reason

    def test_real_name_in_pseudonym_rejects_entire_file(self, teacher):
        csv_with_name = (
            "pseudonym,age,governorate,school_name,attendance_rate,grade_trend,"
            "missed_days_last_term,behavior_notes\n"
            "Mohamed Ben Ali,15,kasserine,School,80,stable,2,notes\n"
        ).encode("utf-8")
        before = YouthCase.objects.count()
        with pytest.raises(ImportValidationError, match="anonymous"):
            ImportService.import_education_csv(actor=teacher, file_content=csv_with_name)
        assert YouthCase.objects.count() == before

    def test_forbidden_name_column_rejects_file(self, teacher):
        csv_bad_header = (
            "name,age,governorate,school_name,attendance_rate,grade_trend,"
            "missed_days_last_term,behavior_notes\n"
            "X,15,kasserine,School,80,stable,2,notes\n"
        ).encode("utf-8")
        with pytest.raises(ImportValidationError, match="anonymous"):
            ImportService.import_education_csv(actor=teacher, file_content=csv_bad_header)

    def test_teacher_import_uses_assigned_governorate(self, teacher):
        csv_other_region = (
            "pseudonym,age,governorate,school_name,attendance_rate,grade_trend,"
            "missed_days_last_term,behavior_notes\n"
            "CSV-SBZ-01,15,sidi_bouzid,Other Region School,70.0,stable,5,notes\n"
        ).encode("utf-8")
        result = ImportService.import_education_csv(actor=teacher, file_content=csv_other_region)
        assert result["created"] == 1
        case = YouthCase.objects.get(pseudonym="CSV-SBZ-01")
        assert case.governorate == Governorate.KASSERINE

    def test_governorate_label_is_accepted(self, teacher):
        csv_label = (
            "pseudonym,age,governorate,school_name,attendance_rate,grade_trend,"
            "missed_days_last_term,behavior_notes\n"
            "CSV-LABEL-01,15,Kasserine,School,80.0,stable,2,notes\n"
        ).encode("utf-8")
        result = ImportService.import_education_csv(actor=teacher, file_content=csv_label)
        assert result["created"] == 1


@pytest.mark.django_db
class TestWorkflow:
    def test_counselor_transition(self, teacher, counselor):
        case = CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="WF-01",
            age=13,
            governorate=Governorate.KASSERINE,
            school_name="School",
            attendance_rate=Decimal("65"),
            grade_trend="declining",
            missed_days_last_term=10,
            behavior_notes="",
        )
        CaseService.transition_status(
            case=case,
            actor=counselor,
            to_status=CaseStatus.IN_REVIEW,
        )
        case.refresh_from_db()
        assert case.status == CaseStatus.IN_REVIEW

    def test_teacher_cannot_transition(self, teacher, counselor):
        case = CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="WF-02",
            age=13,
            governorate=Governorate.KASSERINE,
            school_name="School",
            attendance_rate=Decimal("90"),
            grade_trend="stable",
            missed_days_last_term=2,
            behavior_notes="",
        )
        with pytest.raises(PermissionError):
            CaseService.transition_status(
                case=case,
                actor=teacher,
                to_status=CaseStatus.IN_REVIEW,
            )

    def test_teacher_cannot_intake_outside_governorate(self, teacher):
        with pytest.raises(PermissionError, match="assigned governorate"):
            CaseService.create_case_from_intake(
                actor=teacher,
                pseudonym="WF-03",
                age=14,
                governorate=Governorate.SIDI_BOUZID,
                school_name="School",
                attendance_rate=Decimal("70"),
                grade_trend="stable",
                missed_days_last_term=5,
                behavior_notes="",
            )


@pytest.mark.django_db
class TestDashboardMetrics:
    def test_counselor_cases_scoped_to_governorate(self, counselor, admin):
        CaseService.create_case_from_intake(
            actor=admin,
            pseudonym="SCOPE-SBZ",
            age=14,
            governorate=Governorate.SIDI_BOUZID,
            school_name="School",
            attendance_rate=Decimal("80"),
            grade_trend="stable",
            missed_days_last_term=2,
            behavior_notes="",
        )
        CaseService.create_case_from_intake(
            actor=admin,
            pseudonym="SCOPE-KAS",
            age=14,
            governorate=Governorate.KASSERINE,
            school_name="School",
            attendance_rate=Decimal("80"),
            grade_trend="stable",
            missed_days_last_term=2,
            behavior_notes="",
        )
        counselor.governorate = Governorate.SIDI_BOUZID
        counselor.save()
        scoped = CaseService.cases_for_user(counselor)
        codes = set(scoped.values_list("pseudonym", flat=True))
        assert "SCOPE-SBZ" in codes
        assert "SCOPE-KAS" not in codes

    def test_teacher_metrics_scoped_to_governorate(self, teacher, admin):
        CaseService.create_case_from_intake(
            actor=teacher,
            pseudonym="DM-01",
            age=14,
            governorate=Governorate.KASSERINE,
            school_name="School",
            attendance_rate=Decimal("80"),
            grade_trend="stable",
            missed_days_last_term=2,
            behavior_notes="",
        )
        CaseService.create_case_from_intake(
            actor=admin,
            pseudonym="DM-02",
            age=14,
            governorate=Governorate.SIDI_BOUZID,
            school_name="School",
            attendance_rate=Decimal("80"),
            grade_trend="stable",
            missed_days_last_term=2,
            behavior_notes="",
        )
        teacher_metrics = CaseService.dashboard_metrics(teacher)
        all_metrics = CaseService.dashboard_metrics(admin)
        assert teacher_metrics["total_cases"] < all_metrics["total_cases"]
        assert teacher_metrics["scoped"] is True
