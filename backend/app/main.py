from typing import Any
from celery.result import AsyncResult
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.bibliometrics.router import router as bibliometrics_router
from app.core.config import get_settings
from app.discovery.router import router as discovery_router
from app.prisma.router import router as prisma_router
from app.projects.router import router as projects_router
from app.screening.router import router as screening_router
from app.settings_api.router import router as settings_router
from app.verification.router import router as verification_router
from app.wiki.router import router as wiki_router
from app.worker import celery_app
from app.writer.router import router as writer_router

settings = get_settings()

app = FastAPI(
    title="ResearchHub API",
    description="Unified self-hosted academic research platform",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects_router, prefix="/api")
app.include_router(discovery_router, prefix="/api")
app.include_router(bibliometrics_router, prefix="/api")
app.include_router(screening_router, prefix="/api")
app.include_router(verification_router, prefix="/api")
app.include_router(writer_router, prefix="/api")
app.include_router(wiki_router, prefix="/api")
app.include_router(prisma_router, prefix="/api")
app.include_router(settings_router, prefix="/api")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "app": settings.APP_NAME}


@app.get("/api/tasks/{task_id}")
async def get_task_status(task_id: str) -> dict[str, Any]:
    res = AsyncResult(task_id, app=celery_app)
    return {
        "task_id": task_id,
        "status": res.status,
        "result": res.result if res.ready() else None,
    }
