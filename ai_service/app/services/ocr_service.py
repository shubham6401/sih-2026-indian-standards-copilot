"""Optional OCR service gated by runtime Tesseract binary verification."""

import importlib.util
import io
import shutil
import subprocess
from typing import Any

from app.schemas.document import OcrCapabilities


def get_ocr_status() -> OcrCapabilities:
    """Verify pytesseract, Pillow, and an executable Tesseract binary at runtime."""
    pytesseract_installed = importlib.util.find_spec("pytesseract") is not None
    pillow_installed = importlib.util.find_spec("PIL") is not None
    tesseract_path = shutil.which("tesseract")
    tesseract_binary_found = tesseract_path is not None
    tesseract_version: str | None = None

    if tesseract_binary_found and tesseract_path:
        try:
            proc = subprocess.run(
                [tesseract_path, "--version"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout:
                tesseract_version = proc.stdout.splitlines()[0].strip()
            else:
                tesseract_binary_found = False
        except (OSError, subprocess.SubprocessError):
            tesseract_binary_found = False

    available = pytesseract_installed and pillow_installed and tesseract_binary_found

    if available:
        reason = f"OCR available via {tesseract_version or 'tesseract'}."
    elif not pytesseract_installed:
        reason = "pytesseract package is not installed."
    elif not pillow_installed:
        reason = "Pillow package is not installed."
    else:
        reason = "Tesseract binary ('tesseract') not found on system PATH; OCR is unavailable."

    return OcrCapabilities(
        available=available,
        pytesseract_installed=pytesseract_installed,
        tesseract_binary_found=tesseract_binary_found,
        tesseract_version=tesseract_version,
        pillow_installed=pillow_installed,
        reason=reason,
    )


def extract_page_images_with_ocr(page_obj: Any, page_number: int) -> tuple[str, list[str]]:
    """
    Attempt OCR on embedded images inside a pypdf page if Tesseract is verified available.
    Returns (extracted_text, warnings). Never fabricates text when OCR is unavailable.
    """
    status = get_ocr_status()
    if not status.available:
        return "", [
            f"Page {page_number}: OCR skipped because {status.reason}"
        ]

    import pytesseract
    from PIL import Image

    images = getattr(page_obj, "images", None) or []
    if not images:
        return "", [
            f"Page {page_number}: No embedded images found for OCR extraction."
        ]

    chunks: list[str] = []
    warnings: list[str] = []

    for idx, image_file in enumerate(images, start=1):
        try:
            img = Image.open(io.BytesIO(image_file.data))
            ocr_text = pytesseract.image_to_string(img).strip()
            if ocr_text:
                chunks.append(ocr_text)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Page {page_number} image {idx} OCR failed: {exc}")

    return "\n".join(chunks).strip(), warnings
