import io
from pathlib import Path
import shutil

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.config import settings
from app.main import app

client = TestClient(app)

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_LED_PDF = REPO_ROOT / "client" / "public" / "sample_tenders" / "sample_led_street_light_tender.pdf"


def _build_blank_pdf_bytes(pages: int = 1) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=595, height=842)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _build_encrypted_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    writer.encrypt("confidential-password")
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_real_multipage_sample_pdf_preserves_page_boundaries():
    assert SAMPLE_LED_PDF.exists(), "Sample LED tender PDF fixture missing"
    pdf_bytes = SAMPLE_LED_PDF.read_bytes()

    res = client.post(
        "/extract",
        files={"document": ("sample_led_street_light_tender.pdf", pdf_bytes, "application/pdf")},
        data={"tender_title": "CPWD LED Street Light"},
    )
    assert res.status_code == 200
    data = res.json()

    assert data["success"] is True
    assert data["source_filename"] == "sample_led_street_light_tender.pdf"
    assert data["total_pages"] == 8
    assert data["extraction_status"] == "extracted"
    assert len(data["pages"]) == 8

    # Verify strict per-page indexing and distinct content across pages
    page_numbers = [p["page_number"] for p in data["pages"]]
    assert page_numbers == [1, 2, 3, 4, 5, 6, 7, 8]
    for page in data["pages"]:
        assert page["status"] == "extracted"
        assert page["extraction_method"] in ("pypdf", "pdfplumber")
        assert page["char_count"] > 50

    assert "100W Outdoor LED Street" in data["pages"][0]["text"]
    assert "SECTION 2" in data["pages"][2]["text"]
    assert "SECTION 7" in data["pages"][7]["text"]


def test_invalid_pdf_rejected_with_400():
    res = client.post(
        "/extract",
        files={"document": ("broken.pdf", b"not actually a pdf file", "application/pdf")},
    )
    assert res.status_code == 400
    assert "invalid pdf" in res.json()["detail"].lower()


def test_empty_pdf_rejected_with_400():
    res = client.post(
        "/extract",
        files={"document": ("empty.pdf", b"", "application/pdf")},
    )
    assert res.status_code == 400
    assert "empty" in res.json()["detail"].lower()


def test_non_pdf_extension_rejected_with_400():
    res = client.post(
        "/extract",
        files={"document": ("notes.txt", b"hello world", "text/plain")},
    )
    assert res.status_code == 400
    assert "only pdf" in res.json()["detail"].lower()


def test_password_protected_pdf_rejected_with_400():
    enc_bytes = _build_encrypted_pdf_bytes()
    res = client.post(
        "/extract",
        files={"document": ("locked.pdf", enc_bytes, "application/pdf")},
    )
    assert res.status_code == 400
    assert "password-protected" in res.json()["detail"].lower()


def test_blank_pdf_handles_missing_ocr_without_fabricating_text():
    blank_bytes = _build_blank_pdf_bytes(pages=2)
    res = client.post(
        "/extract",
        files={"document": ("scanned_blank.pdf", blank_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    data = res.json()

    assert data["total_pages"] == 2
    assert data["extraction_status"] == "empty_or_scanned"
    assert data["ocr_used"] is False
    has_tesseract = shutil.which("tesseract") is not None
    assert data["ocr_available"] is has_tesseract
    for page in data["pages"]:
        assert page["text"] == ""
        assert page["char_count"] == 0
        assert page["extraction_method"] == "none"

    assert len(data["warnings"]) >= 1


def test_page_count_and_size_limits_enforced(monkeypatch):
    monkeypatch.setattr(settings, "max_pages", 2)
    three_pages = _build_blank_pdf_bytes(pages=3)
    res = client.post(
        "/extract",
        files={"document": ("large.pdf", three_pages, "application/pdf")},
    )
    assert res.status_code == 400
    assert "exceeding" in res.json()["detail"].lower()

    monkeypatch.setattr(settings, "max_pages", 150)
    monkeypatch.setattr(settings, "max_file_size_bytes", 100)
    res_size = client.post(
        "/extract",
        files={"document": ("big.pdf", three_pages, "application/pdf")},
    )
    assert res_size.status_code == 413
    assert "size limit" in res_size.json()["detail"].lower()


def test_scanned_image_pdf_extracts_via_real_ocr():
    if shutil.which("tesseract") is None:
        return  # Skip safely only if run inside an environment without tesseract binary

    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1200, 300), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=42)
    draw.text((40, 80), "IS 10322 LED STREET LIGHT 100W IP66", fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PDF", resolution=150.0)

    res = client.post(
        "/extract",
        files={"document": ("scanned_image_tender.pdf", buf.getvalue(), "application/pdf")},
        data={"tender_title": "Scanned Tender OCR Test"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["ocr_available"] is True
    assert data["ocr_used"] is True
    assert data["extraction_status"] == "extracted"
    assert "ocr_pytesseract" in data["extraction_methods_used"]
    assert "IS 10322" in data["pages"][0]["text"]
    assert "100W" in data["pages"][0]["text"]
