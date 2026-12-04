from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.routes.documents import router as documents_router
from app.routes.health import router as health_router
from app.routes.retrieval import router as retrieval_router
from app.routes.ml import router as ml_router
from app.routes.rag_agent import router as rag_agent_router


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.service_name,
        version=settings.service_version,
        description="Page-indexed PDF extraction, optional OCR, and grounded structured procurement extraction service.",
    )

    origins = [o.strip() for o in settings.allowed_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["http://localhost:5001"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "x-ai-service-key"],
    )

    app.include_router(health_router)
    app.include_router(documents_router)
    app.include_router(retrieval_router)
    app.include_router(ml_router)
    app.include_router(rag_agent_router)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal document extraction error."},
        )

    return app


app = create_app()
