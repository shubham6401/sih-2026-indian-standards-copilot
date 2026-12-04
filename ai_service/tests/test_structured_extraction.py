from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.document import PageExtraction
from app.services.structured_extractor import extract_structured_procurement

client = TestClient(app)

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_LED_PDF = REPO_ROOT / "client" / "public" / "sample_tenders" / "sample_led_street_light_tender.pdf"


def test_structured_extraction_preserves_page_citations_on_real_pdf():
    pdf_bytes = SAMPLE_LED_PDF.read_bytes()
    res = client.post(
        "/extract",
        files={"document": ("sample_led_street_light_tender.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    structured = res.json()["structured_extraction"]

    # Product name extracted cleanly from Page 1/2
    assert structured["product_name"]["value"] is not None
    assert "LED Street Light" in structured["product_name"]["value"]
    assert structured["product_name"]["source_page"] in (1, 2)
    assert structured["product_name"]["supporting_text"]

    # Indian Standards citations preserve exact page numbers and supporting text
    standards = structured["indian_standards"]
    assert len(standards) >= 3
    codes = {s["normalized_code"] for s in standards}
    assert any("10322" in c for c in codes)
    for citation in standards:
        assert 1 <= citation["source_page"] <= 8
        assert len(citation["supporting_text"]) >= 5

    # Technical specifications & certification/testing clauses include source pages
    assert len(structured["technical_specifications"]) >= 1
    assert len(structured["certification_requirements"]) >= 1
    for item in structured["technical_specifications"] + structured["certification_requirements"]:
        assert 1 <= item["source_page"] <= 8
        assert item["supporting_text"]


def test_structured_extraction_does_not_fabricate_when_content_is_underspecified():
    pages = [
        PageExtraction(
            page_number=1,
            text="Procurement request for general miscellaneous stationery items for office use.",
            char_count=76,
            status="extracted",
            extraction_method="pypdf",
            warnings=[],
        )
    ]

    result = extract_structured_procurement(pages=pages, fallback_title=None)

    assert result.product_name.value is None
    assert result.product_name.uncertain is True
    assert result.indian_standards == []
    assert result.technical_specifications == []
    assert result.testing_requirements == []
    assert result.certification_requirements == []

    missing_fields = {m.field for m in result.ambiguous_or_missing_requirements}
    assert "indian_standards" in missing_fields
    assert "testing_requirements" in missing_fields
    assert "certification_requirements" in missing_fields
