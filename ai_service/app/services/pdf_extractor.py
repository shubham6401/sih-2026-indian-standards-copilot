"""Page-indexed PDF text extraction using pypdf with pdfplumber and optional OCR fallback."""

import io
import re
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.config import settings
from app.schemas.document import PageExtraction
from app.services.ocr_service import extract_page_images_with_ocr, get_ocr_status


class PdfValidationError(Exception):
    """Raised when an uploaded PDF fails structural, size, encryption, or page-limit checks."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class PdfExtractionBundle:
    source_filename: str
    file_size_bytes: int
    total_pages: int
    extraction_status: str
    extraction_methods_used: list[str]
    ocr_used: bool
    ocr_available: bool
    warnings: list[str]
    pages: list[PageExtraction]


def _normalize_page_text(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _extract_page_with_pdfplumber(pdf_bytes: bytes, page_index_zero: int) -> str:
    """Use pdfplumber selectively when pypdf returns sparse or empty text on a page."""
    try:
        import pdfplumber
    except ImportError:
        return ""

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            if page_index_zero >= len(pdf.pages):
                return ""
            page = pdf.pages[page_index_zero]
            parts: list[str] = []
            body = page.extract_text() or ""
            if body.strip():
                parts.append(body.strip())

            # Extract tabular rows if present and not already captured cleanly
            tables = page.extract_tables() or []
            for table in tables:
                for row in table:
                    cells = [str(c).strip() for c in row if c and str(c).strip()]
                    if cells:
                        row_line = " | ".join(cells)
                        if row_line not in body:
                            parts.append(row_line)

            return _normalize_page_text("\n".join(parts))
    except Exception:  # noqa: BLE001
        return ""


def extract_pdf_pages(pdf_bytes: bytes, filename: str) -> PdfExtractionBundle:
    """
    Extract text from a PDF preserving per-page boundaries, extraction methods, and warnings.
    Handles invalid, empty, encrypted, scanned, and oversized PDFs explicitly.
    """
    if not pdf_bytes:
        raise PdfValidationError("Uploaded PDF file is empty (0 bytes).", status_code=400)

    file_size = len(pdf_bytes)
    if file_size > settings.max_file_size_bytes:
        max_mb = settings.max_file_size_bytes // (1024 * 1024)
        raise PdfValidationError(
            f"Uploaded PDF exceeds maximum size limit of {max_mb} MB.",
            status_code=413,
        )

    if not pdf_bytes[:1024].lstrip().startswith(b"%PDF-"):
        raise PdfValidationError("Invalid PDF file: missing %PDF- header signature.", status_code=400)

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes), strict=False)
    except PdfReadError as exc:
        raise PdfValidationError(f"Invalid or corrupted PDF structure: {exc}", status_code=400) from exc
    except Exception as exc:  # noqa: BLE001
        raise PdfValidationError(f"Unable to open PDF document: {exc}", status_code=400) from exc

    if reader.is_encrypted:
        try:
            decrypt_status = reader.decrypt("")
        except Exception as exc:  # noqa: BLE001
            raise PdfValidationError(
                "Password-protected PDFs are not supported. Please upload an unencrypted tender PDF.",
                status_code=400,
            ) from exc
        if not decrypt_status:
            raise PdfValidationError(
                "Password-protected PDFs are not supported. Please upload an unencrypted tender PDF.",
                status_code=400,
            )

    try:
        total_pages = len(reader.pages)
    except Exception as exc:  # noqa: BLE001
        raise PdfValidationError(f"Failed to read PDF page tree: {exc}", status_code=400) from exc

    if total_pages == 0:
        raise PdfValidationError("PDF contains zero pages.", status_code=400)

    if total_pages > settings.max_pages:
        raise PdfValidationError(
            f"PDF has {total_pages} pages, exceeding the synchronous limit of {settings.max_pages} pages.",
            status_code=400,
        )

    ocr_status = get_ocr_status()
    pages: list[PageExtraction] = []
    methods_used: set[str] = set()
    doc_warnings: list[str] = []
    ocr_used = False

    for idx, page in enumerate(reader.pages):
        page_num = idx + 1
        page_warnings: list[str] = []
        method = "none"
        text = ""
        status = "empty"

        # 1. Primary extraction with pypdf
        try:
            raw_pypdf = page.extract_text() or ""
            text = _normalize_page_text(raw_pypdf)
            if text:
                method = "pypdf"
                status = "extracted"
        except Exception as exc:  # noqa: BLE001
            page_warnings.append(f"pypdf error on page {page_num}: {exc}")

        # 2. Selective pdfplumber fallback only if pypdf returned sparse or empty text
        if len(text) < settings.ocr_min_chars_per_page:
            plumber_text = _extract_page_with_pdfplumber(pdf_bytes, idx)
            if len(plumber_text) > len(text):
                text = plumber_text
                method = "pdfplumber"
                status = "extracted"

        # 3. Scanned / image-only check & optional OCR
        if len(text) < settings.ocr_min_chars_per_page:
            has_images = False
            try:
                has_images = len(getattr(page, "images", []) or []) > 0
            except Exception:  # noqa: BLE001
                has_images = False

            if has_images or not text:
                ocr_text, ocr_warns = extract_page_images_with_ocr(page, page_num)
                page_warnings.extend(ocr_warns)
                if ocr_text:
                    text = _normalize_page_text(ocr_text)
                    method = "ocr_pytesseract"
                    status = "extracted"
                    ocr_used = True
                elif not text:
                    status = "scanned_unreadable" if has_images else "empty"
                    if has_images and not ocr_status.available:
                        page_warnings.append(
                            f"Page {page_num} contains image content with no extractable text layer; OCR unavailable."
                        )

        if method != "none":
            methods_used.add(method)

        doc_warnings.extend(page_warnings)
        pages.append(
            PageExtraction(
                page_number=page_num,
                text=text,
                char_count=len(text),
                status=status,
                extraction_method=method,
                warnings=page_warnings,
            )
        )

    extracted_pages = sum(1 for p in pages if p.status == "extracted" and p.char_count > 0)
    if extracted_pages == total_pages:
        extraction_status = "extracted"
    elif extracted_pages > 0:
        extraction_status = "partial"
    else:
        extraction_status = "empty_or_scanned"
        doc_warnings.append("No readable text could be extracted from any page of this PDF.")

    # Deduplicate document warnings while preserving order
    unique_warnings = list(dict.fromkeys(doc_warnings))

    return PdfExtractionBundle(
        source_filename=filename,
        file_size_bytes=file_size,
        total_pages=total_pages,
        extraction_status=extraction_status,
        extraction_methods_used=sorted(methods_used),
        ocr_used=ocr_used,
        ocr_available=ocr_status.available,
        warnings=unique_warnings,
        pages=pages,
    )
