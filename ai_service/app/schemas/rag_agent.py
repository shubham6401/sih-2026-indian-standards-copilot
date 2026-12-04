from typing import Any, Literal
from pydantic import BaseModel, Field


class RagQueryRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=5000)
    top_k: int = Field(default=4, ge=1, le=10)
    chunk_top_k: int = Field(default=3, ge=1, le=8)
    gemini_api_key: str | None = None


class RagCitation(BaseModel):
    source_type: Literal["indian_standard", "tender_document_chunk"]
    source_id: str
    standard_number: str | None = None
    edition: str | None = None
    page_number: int | None = None
    excerpt: str
    semantic_score: float
    hybrid_score: float | None = None


class RagQueryResponse(BaseModel):
    success: bool = True
    query: str
    mode: Literal["llm_grounded", "retrieval_extractive", "abstained"]
    abstained: bool
    abstention_reason: str | None = None
    answer: str
    citations: list[RagCitation] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    max_semantic_score: float
    abstention_threshold: float
    llm_used: bool
    llm_provider: str | None = None
    latency_ms: float
    disclaimer: str = (
        "Evidence-grounded advisory output. Verify active BIS editions and statutory QCO mandates on manakonline.in."
    )


class AgentAnalyzeRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=8000)
    human_approved_export: bool = False
    max_steps: int = Field(default=8, ge=3, le=15)
    gemini_api_key: str | None = None


class AgentTraceStep(BaseModel):
    step: int
    node: str
    tool: str
    status: Literal["ok", "warning", "abstained", "clarification_needed", "awaiting_approval"]
    summary: str
    latency_ms: float


class AgentAnalyzeResponse(BaseModel):
    success: bool = True
    query: str
    status: Literal["completed", "clarification_required", "abstained", "awaiting_human_approval"]
    clarification_questions: list[str] = Field(default_factory=list)
    predicted_domain: str | None = None
    domain_probability: float | None = None
    is_underspecified_sparse: bool | None = None
    recommended_standards: list[dict[str, Any]] = Field(default_factory=list)
    version_alerts: list[dict[str, Any]] = Field(default_factory=list)
    missing_requirements: list[str] = Field(default_factory=list)
    citations: list[RagCitation] = Field(default_factory=list)
    rag_answer: str = ""
    compliance_report: dict[str, Any] | None = None
    requires_human_approval: bool = True
    human_approved_export: bool = False
    agent_trace: list[AgentTraceStep] = Field(default_factory=list)
    total_latency_ms: float
