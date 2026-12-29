import csv
import io
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.models.models import Extraction, ExtractionColumn, Paper, Project, Screening

router = APIRouter(prefix="/screening", tags=["screening"])

DEFAULT_COLUMNS = [
    ("Sample Size", "Number of participants, subjects, or samples analyzed"),
    ("Study Design", "e.g., RCT, Cohort, Meta-Analysis, Case-Control, Qualitative"),
    ("Methodology", "Core intervention, model, or analytical method used"),
    ("Key Findings", "Primary empirical results and effect sizes"),
    ("Limitations", "Key methodological limitations or biases noted"),
]


class RunScreeningRequest(BaseModel):
    project_id: int
    inclusion_criteria: str | None = None


class UpdateScreeningRequest(BaseModel):
    decision: str
    reasoning: str | None = None
    exclusion_reason: str | None = None
    tags: list[str] | None = None


class CreateColumnRequest(BaseModel):
    project_id: int
    name: str
    description: str = ""


class RunExtractionRequest(BaseModel):
    project_id: int
    paper_ids: list[int] | None = None


@router.get("/papers")
async def list_screenings(
    project_id: int = Query(...),
    decision: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = (
        select(Paper, Screening)
        .outerjoin(Screening, Screening.paper_id == Paper.id)
        .where(Paper.project_id == project_id)
        .order_by(Paper.id.desc())
    )
    rows = (await db.execute(stmt)).all()
    out = []
    for paper, scr in rows:
        dec = scr.decision if scr else "pending"
        if decision and dec != decision:
            continue
        out.append(
            {
                "paper_id": paper.id,
                "title": paper.title,
                "abstract": paper.abstract,
                "authors": paper.authors,
                "year": paper.year,
                "doi": paper.doi,
                "has_pdf": bool(paper.pdf_path),
                "stage": scr.stage if scr else "stage1",
                "decision": dec,
                "reasoning": scr.reasoning if scr else "",
                "exclusion_reason": scr.exclusion_reason if scr else None,
                "tags": scr.tags if scr else [],
            }
        )
    return out


@router.post("/run-stage1")
async def run_stage1(
    payload: RunScreeningRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    proj = (
        await db.execute(select(Project).where(Project.id == payload.project_id))
    ).scalar_one_or_none()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    criteria = payload.inclusion_criteria or proj.inclusion_criteria
    if payload.inclusion_criteria:
        proj.inclusion_criteria = payload.inclusion_criteria
        await db.commit()

    from app.worker import screen_stage1_task

    task = screen_stage1_task.delay(payload.project_id, criteria)
    return {"task_id": task.id, "status": "queued", "stage": "stage1"}


@router.post("/run-stage2")
async def run_stage2(
    payload: RunScreeningRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    proj = (
        await db.execute(select(Project).where(Project.id == payload.project_id))
    ).scalar_one_or_none()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    criteria = payload.inclusion_criteria or proj.inclusion_criteria

    from app.worker import screen_stage2_task

    task = screen_stage2_task.delay(payload.project_id, criteria)
    return {"task_id": task.id, "status": "queued", "stage": "stage2"}


@router.patch("/papers/{paper_id}")
async def update_screening(
    paper_id: int,
    payload: UpdateScreeningRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    scr = (
        await db.execute(select(Screening).where(Screening.paper_id == paper_id))
    ).scalar_one_or_none()
    if not scr:
        paper = (await db.execute(select(Paper).where(Paper.id == paper_id))).scalar_one_or_none()
        if not paper:
            raise HTTPException(status_code=404, detail="Paper not found")
        scr = Screening(project_id=paper.project_id, paper_id=paper_id)
        db.add(scr)

    scr.decision = payload.decision
    if payload.reasoning is not None:
        scr.reasoning = payload.reasoning
    if payload.exclusion_reason is not None:
        scr.exclusion_reason = payload.exclusion_reason
    if payload.tags is not None:
        scr.tags = payload.tags
    await db.commit()
    return {"paper_id": paper_id, "decision": scr.decision, "tags": scr.tags}


@router.get("/columns")
async def get_columns(
    project_id: int = Query(...), db: AsyncSession = Depends(get_db)
) -> list[dict[str, Any]]:
    cols = (
        await db.execute(
            select(ExtractionColumn)
            .where(ExtractionColumn.project_id == project_id)
            .order_by(ExtractionColumn.id.asc())
        )
    ).scalars().all()
    if not cols:
        for name, desc in DEFAULT_COLUMNS:
            c = ExtractionColumn(project_id=project_id, name=name, description=desc)
            db.add(c)
        await db.commit()
        cols = (
            await db.execute(
                select(ExtractionColumn)
                .where(ExtractionColumn.project_id == project_id)
                .order_by(ExtractionColumn.id.asc())
            )
        ).scalars().all()

    return [{"id": c.id, "name": c.name, "description": c.description} for c in cols]


@router.post("/columns")
async def create_column(
    payload: CreateColumnRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    col = ExtractionColumn(
        project_id=payload.project_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
    )
    db.add(col)
    await db.commit()
    await db.refresh(col)
    return {"id": col.id, "name": col.name, "description": col.description}


@router.delete("/columns/{col_id}")
async def delete_column(col_id: int, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    col = (
        await db.execute(select(ExtractionColumn).where(ExtractionColumn.id == col_id))
    ).scalar_one_or_none()
    if not col:
        raise HTTPException(status_code=404, detail="Column not found")
    await db.delete(col)
    await db.commit()
    return {"deleted": True}


@router.post("/extract")
async def run_extraction(payload: RunExtractionRequest) -> dict[str, Any]:
    from app.worker import extract_table_task

    task = extract_table_task.delay(payload.project_id, payload.paper_ids)
    return {"task_id": task.id, "status": "queued"}


@router.get("/extractions")
async def list_extractions(
    project_id: int = Query(...), db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    cols = (
        await db.execute(
            select(ExtractionColumn)
            .where(ExtractionColumn.project_id == project_id)
            .order_by(ExtractionColumn.id.asc())
        )
    ).scalars().all()

    rows = (
        await db.execute(
            select(Extraction, Paper)
            .join(Paper, Paper.id == Extraction.paper_id)
            .where(Extraction.project_id == project_id)
        )
    ).all()

    papers_map: dict[int, dict[str, Any]] = {}
    for ext, paper in rows:
        if paper.id not in papers_map:
            papers_map[paper.id] = {
                "paper_id": paper.id,
                "title": paper.title,
                "year": paper.year,
                "doi": paper.doi,
                "cells": {},
            }
        papers_map[paper.id]["cells"][ext.column_name] = {
            "value": ext.value,
            "quote": ext.quote,
            "page_number": ext.page_number,
        }

    return {
        "columns": [c.name for c in cols],
        "rows": list(papers_map.values()),
    }


@router.get("/export")
async def export_data(
    project_id: int = Query(...),
    kind: str = Query("screening", pattern="^(screening|extractions)$"),
    format: str = Query("csv", pattern="^(csv|json)$"),
    db: AsyncSession = Depends(get_db),
) -> Response:
    if kind == "screening":
        data = await list_screenings(project_id=project_id, decision=None, db=db)
        if format == "json":
            return Response(
                content=json.dumps(data, indent=2),
                media_type="application/json",
                headers={"Content-Disposition": f"attachment; filename=screening_{project_id}.json"},
            )
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["paper_id", "title", "year", "doi", "stage", "decision", "exclusion_reason", "tags", "reasoning"])
        for r in data:
            writer.writerow([
                r["paper_id"],
                r["title"],
                r["year"],
                r["doi"],
                r["stage"],
                r["decision"],
                r["exclusion_reason"] or "",
                "; ".join(r["tags"]),
                r["reasoning"],
            ])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=screening_{project_id}.csv"},
        )
    else:
        ext_data = await list_extractions(project_id=project_id, db=db)
        if format == "json":
            return Response(
                content=json.dumps(ext_data, indent=2),
                media_type="application/json",
                headers={"Content-Disposition": f"attachment; filename=extractions_{project_id}.json"},
            )
        buf = io.StringIO()
        writer = csv.writer(buf)
        cols = ext_data["columns"]
        writer.writerow(["paper_id", "title", "year", "doi"] + cols)
        for r in ext_data["rows"]:
            row_vals = [r["paper_id"], r["title"], r["year"], r["doi"]]
            for c in cols:
                cell = r["cells"].get(c, {})
                row_vals.append(cell.get("value", ""))
            writer.writerow(row_vals)
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=extractions_{project_id}.csv"},
        )
