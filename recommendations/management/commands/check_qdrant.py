from django.core.management.base import BaseCommand

from recommendations import qdrant_service


class Command(BaseCommand):
    help = "Verify Qdrant connection (cloud or local) and list collection status."

    def handle(self, *args, **options):
        info = qdrant_service.connection_info()
        self.stdout.write(f"Mode: {info['mode']}")
        if info["mode"] == "cloud":
            self.stdout.write(f"URL: {info['url']}")
        else:
            self.stdout.write(f"Path: {info['path']}")

        client = qdrant_service.get_qdrant_client()
        collections = client.get_collections().collections
        names = [c.name for c in collections]
        self.stdout.write(f"Collections on cluster: {names or '(none yet)'}")

        name = qdrant_service.collection_name()
        if client.collection_exists(name):
            details = client.get_collection(name)
            count = details.points_count
            vec_size = qdrant_service._collection_vector_size(client, name)
            from django.conf import settings

            dim_ok = vec_size == settings.EMBEDDING_DIMENSIONS
            dim_msg = f"vector size {vec_size}"
            if not dim_ok:
                dim_msg += (
                    f" (WARNING: .env expects {settings.EMBEDDING_DIMENSIONS})"
                )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Collection '{name}' exists — {count} vector(s), {dim_msg}."
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f"Collection '{name}' not found. Run: python manage.py index_rag_documents --recreate"
                )
            )
