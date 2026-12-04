from fastapi import APIRouter, Header, HTTPException

from app.config import settings
from app.schemas.retrieval import RetrievalRequest, RetrievalResponse
from app.services.retrieval_service import retriever

router = APIRouter(tags=["Semantic Retrieval"])


@router.post("/retrieve", response_model=RetrievalResponse)
def retrieve_standards(
    payload: RetrievalRequest,
    x_ai_service_key: str | None = Header(default=None),
) -> RetrievalResponse:
    if settings.internal_api_key and x_ai_service_key != settings.internal_api_key:
        raise HTTPException(status_code=401, detail="Invalid internal AI service key.")

    return retriever.search(
        query=payload.query,
        top_k=payload.top_k,
        mode=payload.mode,
        alpha=payload.alpha,
        filters=payload.filters,
        include_chunks=payload.include_chunks,
        chunk_top_k=payload.chunk_top_k,
    )
