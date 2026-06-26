"""Load demo student records from static/data/school_records.csv."""



from pathlib import Path



from django.conf import settings

from django.core.management.base import BaseCommand



from accounts.models import User

from cases.services import ImportService, ImportValidationError

from core.constants import UserRole





# Management command to load demo CSV data into the database

class Command(BaseCommand):

    help = "Import school_records.csv into the database (demo data)."



    def handle(self, *args, **options):

        csv_path = Path(settings.BASE_DIR) / "static" / "data" / "school_records.csv"

        if not csv_path.exists():

            self.stderr.write(self.style.ERROR(f"File not found: {csv_path}"))

            return



        # Use platform admin as the actor for the import

        actor = User.objects.filter(role=UserRole.PLATFORM_ADMIN).first()

        if not actor:

            actor = User.objects.filter(is_superuser=True).first()

        if not actor:

            self.stderr.write(self.style.ERROR("No Platform Admin found. Run createsuperuser first."))

            return



        content = csv_path.read_bytes()

        try:

            result = ImportService.import_education_csv(actor=actor, file_content=content)

        except ImportValidationError as exc:

            self.stderr.write(self.style.ERROR(str(exc)))

            return



        self.stdout.write(

            self.style.SUCCESS(

                f"Imported {result['created']} cases ({result['rejected']} rows skipped)."

            )

        )

