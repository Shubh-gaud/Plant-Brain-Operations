"""
PDF ingestion: extracts text page-by-page and splits it into overlapping chunks,
keeping the source page number on every chunk so citations can point back to an
exact page later. Swap `extract_pages` for a layout-aware parser (e.g. `unstructured`,
or an OCR pass via pytesseract) for scanned documents without a text layer.
"""
from dataclasses import dataclass, field
from pypdf import PdfReader
import re
import uuid


@dataclass
class Chunk:
    id: str
    doc_id: str
    doc_title: str
    page: int
    text: str


def extract_pages(file_path: str) -> list[tuple[int, str]]:
    """Returns a list of (page_number, text) tuples, 1-indexed."""
    reader = PdfReader(file_path)
    pages = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        text = re.sub(r"\s+", " ", text).strip()
        if text:
            pages.append((i + 1, text))
    return pages


def chunk_text(text: str, chunk_size: int = 700, overlap: int = 120) -> list[str]:
    """Word-based sliding window chunking. chunk_size/overlap are in words,
    which approximates ~500-900 tokens per chunk depending on the document."""
    words = text.split()
    if len(words) <= chunk_size:
        return [text] if words else []
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - overlap
    return chunks


def ingest_pdf(file_path: str, doc_id: str, doc_title: str) -> list[Chunk]:
    """Full ingestion for one PDF: extract -> chunk -> attach provenance."""
    pages = extract_pages(file_path)
    chunks: list[Chunk] = []
    for page_num, page_text in pages:
        for piece in chunk_text(page_text):
            chunks.append(
                Chunk(
                    id=str(uuid.uuid4()),
                    doc_id=doc_id,
                    doc_title=doc_title,
                    page=page_num,
                    text=piece,
                )
            )
    return chunks
