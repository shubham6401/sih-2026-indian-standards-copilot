from fastapi import APIRouter, Header, HTTPException

from app.config import settings
from app.schemas.rag_agent import (
    AgentAnalyzeRequest,
    AgentAnalyzeResponse,
    RagQueryRequest,
    RagQueryResponse,
)
from app.services.agent_service import run_procurement_agent
from app.services.rag_service import run_grounded_rag

router = APIRouter(tags=["Grounded RAG & LangGraph Agent"])


@router.post("/rag/query", response_model=RagQueryResponse)
def rag_query(
    payload: RagQueryRequest,
    x_ai_service_key: str | None = Header(default=None),
) -> RagQueryResponse:
    if settings.internal_api_key and x_ai_service_key != settings.internal_api_key:
        raise HTTPException(status_code=401, detail="Invalid internal AI service key.")
    return run_grounded_rag(
        query=payload.query,
        top_k=payload.top_k,
        chunk_top_k=payload.chunk_top_k,
        gemini_api_key=payload.gemini_api_key,
    )


@router.post("/agent/analyze", response_model=AgentAnalyzeResponse)
def agent_analyze(
    payload: AgentAnalyzeRequest,
    x_ai_service_key: str | None = Header(default=None),
) -> AgentAnalyzeResponse:
    if settings.internal_api_key and x_ai_service_key != settings.internal_api_key:
        raise HTTPException(status_code=401, detail="Invalid internal AI service key.")
    return run_procurement_agent(
        query=payload.query,
        human_approved_export=payload.human_approved_export,
        max_steps=payload.max_steps,
        gemini_api_key=payload.gemini_api_key,
    )
