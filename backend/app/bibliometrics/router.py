from typing import Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bibliometrics.graph import build_bibliometric_network
from app.core.db import get_db
from app.models.models import Paper

router = APIRouter(prefix="/bibliometrics", tags=["bibliometrics"])


@router.get("/network")
async def get_network(
    project_id: int = Query(...),
    network_type: str = Query("citation", pattern="^(citation|coauthorship|cocitation|keyword)$"),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    papers = (
        await db.execute(select(Paper).where(Paper.project_id == project_id))
    ).scalars().all()
    return build_bibliometric_network(list(papers), network_type=network_type)
