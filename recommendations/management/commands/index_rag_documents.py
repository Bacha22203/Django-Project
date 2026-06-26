from django.core.management.base import BaseCommand

from recommendations.document_loader import iter_indexable_pdfs, knowledge_base_dir
from recommendations.indexing import index_knowledge_base


class Command(BaseCommand):
    help = "Vectorize knowledge-base PDFs (01–08) and store chunks in Qdrant."

    def add_arguments(self, parser):
        parser.add_argument(
            "--recreate",
            action="store_true",
            help="Drop and recreate the Qdrant collection before indexing.",
        )

    def handle(self, *args, **options):
        # Make sure PDF files exist before indexing
        base = knowledge_base_dir()
        pdfs = iter_indexable_pdfs()
        if not pdfs:
            self.stderr.write(
                self.style.ERROR(
                    f"No indexable PDFs found in {base}. "
                    "Expected files like 01_Student_Risk_Assessment_Protocol.pdf"
                )
            )
            return

        self.stdout.write(f"Found {len(pdfs)} PDF(s) in {base}")
        count = index_knowledge_base(recreate=options["recreate"])
        self.stdout.write(self.style.SUCCESS(f"Indexed {count} chunk(s) into Qdrant."))
