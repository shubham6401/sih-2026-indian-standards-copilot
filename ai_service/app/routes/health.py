from datetime import datetime, timezone
import importlib.util
import sys

from fastapi import APIRouter

from app.config import settings
from app.schemas.document import CapabilitiesResponse, HealthResponse
from app.services.ocr_service import get_ocr_status
from app.services.retrieval_service import retriever
from app.services.ml_service import ml_service

router = APIRouter(tags=["Health & Capabilities"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="online",
        service=settings.service_name,
        version=settings.service_version,
        python_version=sys.version.split()[0],
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/capabilities", response_model=CapabilitiesResponse)
def capabilities() -> CapabilitiesResponse:
    pypdf_available = importlib.util.find_spec("pypdf") is not None
    pdfplumber_available = importlib.util.find_spec("pdfplumber") is not None
    ocr_status = get_ocr_status()

    return CapabilitiesResponse(
        service=settings.service_name,
        version=settings.service_version,
        python_version=sys.version.split()[0],
        pdf_extraction={
            "available": pypdf_available,
            "primary_engine": "pypdf" if pypdf_available else None,
            "fallback_engine": "pdfplumber" if pdfplumber_available else None,
            "page_indexed": True,
        },
        ocr=ocr_status,
        structured_extraction={
            "available": True,
            "mode": "deterministic_rule_and_regex",
            "source_page_grounding": True,
        },
        semantic_retrieval=retriever.get_status(),
        ml_classification=ml_service.get_status(),
        rag_and_agent={
            "rag_available": True,
            "langgraph_agent_available": True,
            "llm_configured": bool(settings.gemini_api_key.strip()),
            "abstention_threshold": settings.rag_abstention_threshold,
            "human_approval_gate": True,
        },
        limits={
            "max_file_size_bytes": settings.max_file_size_bytes,
            "max_pages": settings.max_pages,
        },
    )
