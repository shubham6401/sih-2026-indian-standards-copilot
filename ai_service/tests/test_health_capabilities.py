import shutil
import sys

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "online"
    assert data["python_version"].startswith("3.12")
    assert "timestamp" in data


def test_capabilities_reports_real_ocr_and_pdf_support():
    res = client.get("/capabilities")
    assert res.status_code == 200
    data = res.json()

    assert data["python_version"].startswith("3.12")
    assert data["pdf_extraction"]["available"] is True
    assert data["pdf_extraction"]["primary_engine"] == "pypdf"
    assert data["pdf_extraction"]["page_indexed"] is True

    # OCR availability must strictly match runtime binary presence
    has_tesseract_binary = shutil.which("tesseract") is not None
    assert data["ocr"]["tesseract_binary_found"] is has_tesseract_binary
    assert data["ocr"]["available"] is has_tesseract_binary
    if not has_tesseract_binary:
        assert "not found" in data["ocr"]["reason"].lower()
