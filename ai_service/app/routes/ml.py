from fastapi import APIRouter, Header, HTTPException

from app.config import settings
from app.schemas.ml import MlClassifyRequest, MlClassifyResponse
from app.services.ml_service import ml_service

router = APIRouter(tags=["Machine Learning & Evaluation"])


@router.post("/ml/classify", response_model=MlClassifyResponse)
def classify_procurement_text(
    payload: MlClassifyRequest,
    x_ai_service_key: str | None = Header(default=None),
) -> MlClassifyResponse:
    if settings.internal_api_key and x_ai_service_key != settings.internal_api_key:
        raise HTTPException(status_code=401, detail="Invalid internal AI service key.")
    return ml_service.classify_and_audit(payload.text)


@router.get("/ml/metrics")
def get_experiment_metrics():
    reports = ml_service.get_experiment_reports()
    return {
        "success": True,
        "ml_status": ml_service.get_status(),
        "experiments": reports,
    }
