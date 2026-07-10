"""Tests for pdf_service, using a hand-built minimal single-page PDF (no extra
dependency needed just to produce test fixtures)."""
import pytest

from app.services.pdf_service import extract_text_from_pdf


def _build_minimal_pdf(text: str) -> bytes:
    content_stream = f"BT /F1 24 Tf 72 700 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> "
        b"/MediaBox [0 0 612 792] /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content_stream)).encode() + b" >>\nstream\n"
        + content_stream + b"\nendstream",
    ]

    pdf = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"

    xref_offset = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n".encode()
    pdf += b"0000000000 65535 f \n"
    for offset in offsets:
        pdf += f"{offset:010} 00000 n \n".encode()
    pdf += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n".encode()
        + f"startxref\n{xref_offset}\n%%EOF".encode()
    )
    return pdf


def test_extract_text_from_pdf_returns_text():
    pdf_bytes = _build_minimal_pdf("Sample Resume Text")

    text = extract_text_from_pdf(pdf_bytes)

    assert "Sample Resume Text" in text


def test_extract_text_from_pdf_raises_on_empty_text():
    pdf_bytes = _build_minimal_pdf("")

    with pytest.raises(ValueError):
        extract_text_from_pdf(pdf_bytes)
