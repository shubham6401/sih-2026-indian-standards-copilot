from typing import Any, Literal
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["online"] = "online"
    service: str
    version: str
    python_version: str
    timestamp: str


class OcrCapabilities(BaseModel):
    available: bool
    pytesseract_installed: bool
    tesseract_binary_found: bool
    tesseract_version: str | None = None
    pillow_installed: bool
    reason: str


class CapabilitiesResponse(BaseModel):
    service: str
    version: str
    python_version: str
    pdf_extraction: dict[str, Any]
    ocr: OcrCapabilities
    structured_extraction: dict[str, Any]
    semantic_retrieval: dict[str, Any] = Field(default_factory=dict)
    ml_classification: dict[str, Any] = Field(default_factory=dict)
    rag_and_agent: dict[str, Any] = Field(default_factory=dict)
    limits: dict[str, int]


class PageExtraction(BaseModel):
    page_number: int = Field(..., ge=1)
    text: str = ""
    char_count: int = Field(..., ge=0)
    status: Literal["extracted", "empty", "scanned_unreadable", "failed"]
    extraction_method: Literal["pypdf", "pdfplumber", "ocr_pytesseract", "none"]
    warnings: list[str] = Field(default_factory=list)


class ExtractedProductField(BaseModel):
    value: str | None = None
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    uncertain: bool = True
    source_page: int | None = None
    supporting_text: str | None = None


class TechnicalSpecItem(BaseModel):
    parameter: str
    value: str
    unit: str | None = None
    source_page: int
    supporting_text: str


class IndianStandardCitation(BaseModel):
    standard_number: str
    normalized_code: str
    year: str | None = None
    part_section: str | None = None
    source_page: int
    supporting_text: str


class RequirementEvidenceItem(BaseModel):
    requirement: str
    category: str
    standard_ref: str | None = None
    scheme: str | None = None
    authority: str | None = None
    source_page: int
    supporting_text: str


class QuantityItem(BaseModel):
    quantity: str
    unit: str
    context: str
    source_page: int
    supporting_text: str


class MissingOrAmbiguousItem(BaseModel):
    field: str
    severity: Literal["HIGH", "MEDIUM", "LOW"]
    reason: str
    source_page: int | None = None


class StructuredProcurementOutput(BaseModel):
    product_name: ExtractedProductField
    technical_specifications: list[TechnicalSpecItem] = Field(default_factory=list)
    indian_standards: list[IndianStandardCitation] = Field(default_factory=list)
    testing_requirements: list[RequirementEvidenceItem] = Field(default_factory=list)
    certification_requirements: list[RequirementEvidenceItem] = Field(default_factory=list)
    safety_requirements: list[RequirementEvidenceItem] = Field(default_factory=list)
    installation_requirements: list[RequirementEvidenceItem] = Field(default_factory=list)
    quantities_and_units: list[QuantityItem] = Field(default_factory=list)
    ambiguous_or_missing_requirements: list[MissingOrAmbiguousItem] = Field(default_factory=list)


class DocumentExtractionResponse(BaseModel):
    success: bool
    source_filename: str
    file_size_bytes: int
    total_pages: int
    extraction_status: Literal["extracted", "partial", "empty_or_scanned"]
    extraction_methods_used: list[str] = Field(default_factory=list)
    ocr_used: bool = False
    ocr_available: bool = False
    warnings: list[str] = Field(default_factory=list)
    pages: list[PageExtraction] = Field(default_factory=list)
    structured_extraction: StructuredProcurementOutput
