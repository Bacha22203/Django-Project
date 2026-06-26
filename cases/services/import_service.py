"""CSV import for Scenario 1 with schema validation and failure-safe behavior."""



import csv

import io

from decimal import Decimal, InvalidOperation



from accounts.models import User

from cases.services.case_service import CaseService

from core.intake_validation import (

    reject_forbidden_csv_headers,

    resolve_governorate_code,

    validate_pseudonym_anonymous,

)

from governance.models import AuditLog

from governance.services import AuditService





# Column names that must be present in every upload

REQUIRED_COLUMNS = {

    "pseudonym",

    "age",

    "governorate",

    "school_name",

    "attendance_rate",

    "grade_trend",

    "missed_days_last_term",

    "behavior_notes",

}





class ImportValidationError(Exception):

    def __init__(self, message: str, row_number: int | None = None):

        self.row_number = row_number

        super().__init__(message)





class ImportService:

    @staticmethod

    def _teacher_message(technical_reason: str) -> str:

        """Map internal validation detail to a short message for teachers."""

        lower = technical_reason.lower()

        if "identity columns" in lower:

            return (

                "File rejected — student records must stay anonymous. "

                "Remove name columns and try again."

            )

        if "missing required columns" in lower:

            return (

                "File rejected — invalid format. "

                "Use the correct CSV file and try again."

            )

        if "utf-8" in lower:

            return (

                "File rejected — we could not read this file. "

                "Save it as a CSV and try again."

            )

        if "no header" in lower or "no data rows" in lower or "empty" in lower:

            return "File rejected — the file looks empty. Try another file."

        if any(

            phrase in lower

            for phrase in (

                "anonymized",

                "real name",

                "personal name",

                "student code",

            )

        ):

            return (

                "File rejected — records must stay anonymous. "

                "Do not use real student names."

            )

        if technical_reason.startswith("Row "):

            return "File rejected — invalid format. Check your file and try again."

        return "File rejected — try another file."



    @staticmethod

    def _fail_import(actor: User, technical_reason: str, correlation_id: str | None) -> None:

        AuditService.log(

            actor=actor,

            action="csv_import_failed",

            result=AuditLog.Result.FAILURE,

            reason=technical_reason,

            correlation_id=correlation_id,

        )

        raise ImportValidationError(ImportService._teacher_message(technical_reason))



    @staticmethod

    def _parse_row(row_num: int, row: dict) -> dict:

        normalized = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}



        try:

            pseudonym = validate_pseudonym_anonymous(normalized["pseudonym"])

            age = int(normalized["age"])

            if age < 10 or age > 18:

                raise ValueError("age must be between 10 and 18")



            attendance = Decimal(normalized["attendance_rate"])

            if attendance < 0 or attendance > 100:

                raise ValueError("attendance_rate must be 0–100")



            grade_trend = normalized["grade_trend"].lower()

            if grade_trend not in ("improving", "stable", "declining"):

                raise ValueError("grade_trend must be improving, stable, or declining")



            return {

                "pseudonym": pseudonym,

                "age": age,

                "governorate": resolve_governorate_code(normalized["governorate"]),

                "school_name": normalized["school_name"],

                "attendance_rate": attendance,

                "grade_trend": grade_trend,

                "missed_days_last_term": int(normalized["missed_days_last_term"]),

                "behavior_notes": normalized["behavior_notes"],

                "support_sessions_count": int(normalized.get("support_sessions_count") or 0),

            }

        except (ValueError, InvalidOperation, KeyError) as exc:

            raise ImportValidationError(f"Row {row_num}: {exc}", row_number=row_num) from exc



    @staticmethod

    def import_education_csv(

        *,

        actor: User,

        file_content: bytes,

        correlation_id: str | None = None,

    ) -> dict:

        """

        Import synthetic school dataset.

        Validates the entire file first; on failure nothing is imported.

        """

        # Read file as text

        try:

            text = file_content.decode("utf-8-sig")

        except UnicodeDecodeError:

            ImportService._fail_import(

                actor, "File must be UTF-8 encoded CSV.", correlation_id

            )



        reader = csv.DictReader(io.StringIO(text))

        if not reader.fieldnames:

            ImportService._fail_import(

                actor, "CSV file is empty or has no header row.", correlation_id

            )



        # Check headers — reject real names, require all columns

        headers = {h.strip().lower() for h in reader.fieldnames if h}

        try:

            reject_forbidden_csv_headers(headers)

        except ValueError as exc:

            ImportService._fail_import(actor, str(exc), correlation_id)



        missing = REQUIRED_COLUMNS - headers

        if missing:

            ImportService._fail_import(

                actor,

                f"Missing required columns: {', '.join(sorted(missing))}",

                correlation_id,

            )



        rows = list(reader)

        if not rows:

            ImportService._fail_import(actor, "CSV file has no data rows.", correlation_id)



        # Validate every row before creating any cases

        parsed_rows: list[dict] = []

        for row_num, row in enumerate(rows, start=2):

            try:

                parsed_rows.append(ImportService._parse_row(row_num, row))

            except ImportValidationError as exc:

                ImportService._fail_import(actor, str(exc), correlation_id)



        # Teachers can only import into their own region

        if actor.is_teacher and actor.governorate:

            for payload in parsed_rows:

                payload["governorate"] = actor.governorate



        # Create one case per valid row

        created = 0

        for payload in parsed_rows:

            try:

                CaseService.create_case_from_intake(

                    actor=actor,

                    correlation_id=correlation_id,

                    **payload,

                )

                created += 1

            except PermissionError as exc:

                ImportService._fail_import(actor, str(exc), correlation_id)



        AuditService.log(

            actor=actor,

            action="csv_import_completed",

            result=AuditLog.Result.SUCCESS,

            detail={"created": created, "rejected": 0},

            correlation_id=correlation_id,

        )



        return {"created": created, "rejected": 0, "errors": []}

