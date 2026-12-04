from typing import Literal
from pydantic import BaseModel, Field


class RetrievalFilters(BaseModel):
    category: str | None = None
    status: str | None = None
    exclude_superseded: bool = False
    qco_only: bool = False
    min_year: int | None = None


class RetrievalRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=5000)
    top_k: int = Field(default=5, ge=1, le=23)
    mode: Literal["keyword", "tfidf", "semantic", "hybrid"] = "hybrid"
    alpha: float = Field(default=0.65, ge=0.0, le=1.0)
    filters: RetrievalFilters | None = None
    include_chunks: bool = True
    chunk_top_k: int = Field(default=3, ge=1, le=10)


class StandardSearchResult(BaseModel):
    doc_id: str
    standard_number: str
    title: str
    scope: str
    category: str
    industry: str
    edition: str
    publication_year: int
    status: str
    supersedes: str
    qco_mandatory: bool
    certification_scheme: str
    score: float
    keyword_score: float
    tfidf_score: float
    semantic_score: float
    hybrid_score: float
    matched_keywords: list[str] = Field(default_factory=list)
    retrieval_method: str


class ChunkEvidenceResult(BaseModel):
    chunk_id: str
    source_doc: str
    page_number: int
    extraction_method: str
    text: str
    similarity_score: float


class RetrievalResponse(BaseModel):
    success: bool = True
    query: str
    mode: str
    embedding_model: str
    faiss_enabled: bool
    total_indexed_standards: int
    total_indexed_chunks: int
    latency_ms: float
    results: list[StandardSearchResult] = Field(default_factory=list)
    evidence_chunks: list[ChunkEvidenceResult] = Field(default_factory=list)
