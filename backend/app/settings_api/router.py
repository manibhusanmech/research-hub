from typing import Any
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.llm_client import AsyncLLMClient, get_active_llm_config_async
from app.core.security import encrypt_secret, mask_secret
from app.models.models import LLMSettings

router = APIRouter(prefix="/settings", tags=["settings"])


class UpdateLLMSettingsRequest(BaseModel):
    base_url: str
    api_key: str | None = None
    model_name: str
    embedding_model: str
    temperature: float = 0.2


@router.get("/llm")
async def get_llm_settings(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    cfg = await get_active_llm_config_async(db)
    return {
        "base_url": cfg.base_url,
        "api_key_masked": mask_secret(cfg.api_key),
        "has_api_key": bool(cfg.api_key),
        "model_name": cfg.model_name,
        "embedding_model": cfg.embedding_model,
        "temperature": cfg.temperature,
    }


@router.put("/llm")
async def update_llm_settings(
    payload: UpdateLLMSettingsRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    row = (
        await db.execute(select(LLMSettings).order_by(LLMSettings.id.asc()).limit(1))
    ).scalar_one_or_none()
    if not row:
        row = LLMSettings()
        db.add(row)

    row.base_url = payload.base_url.strip()
    row.model_name = payload.model_name.strip()
    row.embedding_model = payload.embedding_model.strip()
    row.temperature = payload.temperature
    if payload.api_key is not None and payload.api_key.strip():
        row.encrypted_api_key = encrypt_secret(payload.api_key.strip())

    await db.commit()
    cfg = await get_active_llm_config_async(db)
    return {
        "saved": True,
        "base_url": cfg.base_url,
        "api_key_masked": mask_secret(cfg.api_key),
        "has_api_key": bool(cfg.api_key),
        "model_name": cfg.model_name,
        "embedding_model": cfg.embedding_model,
        "temperature": cfg.temperature,
    }


@router.post("/test-llm")
async def test_llm_connection(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    cfg = await get_active_llm_config_async(db)
    if not cfg.api_key:
        return {"ok": False, "error": "No API key configured. Please enter an API key and save."}
    client = AsyncLLMClient(cfg)
    try:
        return await client.test_connection()
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
