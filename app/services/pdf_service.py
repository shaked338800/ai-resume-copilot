"""Extracts plain text from an uploaded PDF resume."""
import io

from pypdf import PdfReader


def extract_text_from_pdf(file_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(file_bytes))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    text = text.strip()

    if not text:
        raise ValueError(
            "No extractable text found in the PDF (it may be a scanned image)."
        )

    return text
