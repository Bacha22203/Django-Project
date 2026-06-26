"""Load and chunk PDF documents from the knowledge-base folder."""

import re
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings
from pypdf import PdfReader

INDEX_FILE_PATTERN = re.compile(r"^0[1-8]_.*\.pdf$", re.IGNORECASE)
CHUNK_SIZE = 450
CHUNK_OVERLAP = 80


@dataclass
class DocumentChunk:
    document_name: str
    source_file: str
    page: int
    text: str


def knowledge_base_dir() -> Path:
    return Path(settings.RAG_KNOWLEDGE_BASE_DIR)


def human_document_name(filename: str) -> str:
    stem = Path(filename).stem
    if stem[:3].isdigit() and stem[2] == "_":
        stem = stem[3:]
    return stem.replace("_", " ").strip()


def iter_indexable_pdfs() -> list[Path]:
    base = knowledge_base_dir()
    if not base.exists():
        return []
    return sorted(
        path
        for path in base.iterdir()
        if path.is_file() and INDEX_FILE_PATTERN.match(path.name)
    )


def _split_text(text: str) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(len(words), start + CHUNK_SIZE)
        chunk = " ".join(words[start:end]).strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(words):
            break
        start = max(0, end - CHUNK_OVERLAP)
    return chunks


def load_pdf_chunks(path: Path) -> list[DocumentChunk]:
    reader = PdfReader(str(path))
    document_name = human_document_name(path.name)
    chunks: list[DocumentChunk] = []
    for page_index, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        for piece in _split_text(text):
            chunks.append(
                DocumentChunk(
                    document_name=document_name,
                    source_file=path.name,
                    page=page_index,
                    text=piece,
                )
            )
    return chunks


def load_all_chunks() -> list[DocumentChunk]:
    all_chunks: list[DocumentChunk] = []
    for pdf_path in iter_indexable_pdfs():
        all_chunks.extend(load_pdf_chunks(pdf_path))
    return all_chunks
