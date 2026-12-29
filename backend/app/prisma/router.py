from collections import Counter
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.models.models import Diagram, Paper, Screening

router = APIRouter(prefix="/prisma", tags=["prisma"])


class SaveDiagramRequest(BaseModel):
    project_id: int | None = None
    title: str
    code: str


@router.get("/generate")
async def generate_prisma(
    project_id: int = Query(...), db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    papers = (
        await db.execute(select(Paper).where(Paper.project_id == project_id))
    ).scalars().all()
    screenings = (
        await db.execute(select(Screening).where(Screening.project_id == project_id))
    ).scalars().all()

    total_identified = len(papers)
    duplicates_removed = sum(1 for p in papers if p.is_duplicate)
    screened = sum(1 for s in screenings if s.decision != "pending")
    excluded = [s for s in screenings if s.decision == "Exclude"]
    maybe_count = sum(1 for s in screenings if s.decision == "Maybe")
    included = sum(1 for s in screenings if s.decision == "Include")

    reason_counts = Counter((s.exclusion_reason or "Did not meet inclusion criteria") for s in excluded)
    reasons_lines = "<br/>".join(f"- {r}: {cnt}" for r, cnt in reason_counts.most_common(5))
    if not reasons_lines:
        reasons_lines = "- None"

    mermaid_code = f"""flowchart TD
    A["Records identified from databases<br/>(n = {total_identified})"] --> B["Records removed before screening:<br/>Duplicates removed (n = {duplicates_removed})"]
    A --> C["Records screened<br/>(n = {screened})"]
    C --> D["Records excluded (n = {len(excluded)})<br/>{reasons_lines}"]
    C --> E["Reports sought / borderline (Maybe)<br/>(n = {maybe_count})"]
    E --> F["Studies included in review<br/>(n = {included})"]
    C --> F"""

    return {
        "counts": {
            "identified": total_identified,
            "duplicates_removed": duplicates_removed,
            "screened": screened,
            "excluded": len(excluded),
            "maybe": maybe_count,
            "included": included,
        },
        "mermaid_code": mermaid_code,
    }


@router.get("/diagrams")
async def list_diagrams(
    project_id: int | None = Query(None), db: AsyncSession = Depends(get_db)
) -> list[dict[str, Any]]:
    stmt = select(Diagram).order_by(Diagram.updated_at.desc())
    if project_id is not None:
        stmt = stmt.where((Diagram.project_id == project_id) | (Diagram.project_id.is_(None)))
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": d.id,
            "project_id": d.project_id,
            "title": d.title,
            "code": d.code,
            "updated_at": d.updated_at.isoformat(),
        }
        for d in rows
    ]


@router.post("/diagrams")
async def save_diagram(
    payload: SaveDiagramRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    d = Diagram(project_id=payload.project_id, title=payload.title.strip(), code=payload.code)
    db.add(d)
    await db.commit()
    await db.refresh(d)
    return {
        "id": d.id,
        "project_id": d.project_id,
        "title": d.title,
        "code": d.code,
        "updated_at": d.updated_at.isoformat(),
    }


@router.delete("/diagrams/{diagram_id}")
async def delete_diagram(diagram_id: int, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    d = (await db.execute(select(Diagram).where(Diagram.id == diagram_id))).scalar_one_or_none()
    if not d:
        raise HTTPException(status_code=404, detail="Diagram not found")
    await db.delete(d)
    await db.commit()
    return {"deleted": True}
