from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile

from app.config import settings
from app.schemas.document import DocumentExtractionResponse
from app.services.pdf_extractor import PdfValidationError, extract_pdf_pages
from app.services.structured_extractor import extract_structured_procurement

router = APIRouter(tags=["Document Intelligence"])


@router.post("/extract", response_model=DocumentExtractionResponse)
async def extract_document(
    document: UploadFile = File(...),
    tender_title: str = Form(default=""),
    x_ai_service_key: str | None = Header(default=None),
) -> DocumentExtractionResponse:
    if settings.internal_api_key and x_ai_service_key != settings.internal_api_key:
        raise HTTPException(status_code=401, detail="Invalid internal AI service key.")

    filename = (document.filename or "uploaded_tender.pdf").strip()
    content_type = (document.content_type or "").lower()
    if not filename.lower().endswith(".pdf") and "pdf" not in content_type:
        raise HTTPException(
            status_code=400,
            detail="Only PDF documents (.pdf) are supported for extraction.",
        )

    pdf_bytes = await document.read()

    try:
        bundle = extract_pdf_pages(pdf_bytes, filename)
    except PdfValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    structured = extract_structured_procurement(
        pages=bundle.pages,
        fallback_title=tender_title,
    )

    return DocumentExtractionResponse(
        success=True,
        source_filename=bundle.source_filename,
        file_size_bytes=bundle.file_size_bytes,
        total_pages=bundle.total_pages,
        extraction_status=bundle.extraction_status,
        extraction_methods_used=bundle.extraction_methods_used,
        ocr_used=bundle.ocr_used,
        ocr_available=bundle.ocr_available,
        warnings=bundle.warnings,
        pages=bundle.pages,
        structured_extraction=structured,
    )
