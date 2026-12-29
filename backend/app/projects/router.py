from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.models.models import Paper, Project

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectCreate(BaseModel):
    name: str
    description: str = ""
    inclusion_criteria: str = (
        "Include empirical studies, clinical trials, systematic reviews, and relevant peer-reviewed papers."
    )


@router.get("")
async def list_projects(db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    rows = (await db.execute(select(Project).order_by(Project.created_at.desc()))).scalars().all()
    if not rows:
        default_proj = Project(
            name="Default Research Project",
            description="Starter workspace for literature discovery, screening, and synthesis.",
        )
        db.add(default_proj)
        await db.commit()
        await db.refresh(default_proj)
        rows = [default_proj]

    counts_res = (
        await db.execute(select(Paper.project_id, func.count(Paper.id)).group_by(Paper.project_id))
    ).all()
    counts = {pid: cnt for pid, cnt in counts_res}

    return [
        {
            "id": p.id,
            "name": p.name,
            "description": p.description,
            "inclusion_criteria": p.inclusion_criteria,
            "paper_count": counts.get(p.id, 0),
            "created_at": p.created_at.isoformat(),
        }
        for p in rows
    ]


@router.post("")
async def create_project(
    payload: ProjectCreate, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    proj = Project(
        name=payload.name.strip(),
        description=payload.description.strip(),
        inclusion_criteria=payload.inclusion_criteria.strip(),
    )
    db.add(proj)
    await db.commit()
    await db.refresh(proj)
    return {
        "id": proj.id,
        "name": proj.name,
        "description": proj.description,
        "inclusion_criteria": proj.inclusion_criteria,
        "paper_count": 0,
        "created_at": proj.created_at.isoformat(),
    }


@router.delete("/{project_id}")
async def delete_project(project_id: int, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    proj = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    await db.delete(proj)
    await db.commit()
    return {"deleted": True}
