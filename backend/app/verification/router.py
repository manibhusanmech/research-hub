import csv
import io
import json
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.discovery.dedup import normalize_doi
from app.models.models import ClaimEvidence, ClaimRun, Paper, Screening

router = APIRouter(prefix="/verification", tags=["verification"])


class CreateClaimRequest(BaseModel):
    claim_text: str
    project_id: int | None = None
    search_local: bool = True


def _serialize_run(run: ClaimRun, evidences: list[ClaimEvidence] | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": run.id,
        "project_id": run.project_id,
        "claim_text": run.claim_text,
        "expanded_queries": run.expanded_queries,
        "status": run.status,
        "error_message": run.error_message,
        "consensus_summary": run.consensus_summary,
        "search_local": run.search_local,
        "created_at": run.created_at.isoformat(),
    }
    if evidences is not None:
        out["evidences"] = [
            {
                "id": e.id,
                "claim_run_id": e.claim_run_id,
                "source_type": e.source_type,
                "paper_id": e.paper_id,
                "external_id": e.external_id,
                "title": e.title,
                "authors": e.authors,
                "year": e.year,
                "citation_count": e.citation_count,
                "study_design": e.study_design,
                "stance": e.stance,
                "confidence": e.confidence,
                "verbatim_quote": e.verbatim_quote,
                "quote_verified": e.quote_verified,
                "reasoning": e.reasoning,
                "url": e.url,
                "created_at": e.created_at.isoformat(),
            }
            for e in evidences
        ]
    return out


@router.post("/claims")
async def create_claim_run(
    payload: CreateClaimRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    run = ClaimRun(
        project_id=payload.project_id,
        claim_text=payload.claim_text.strip(),
        expanded_queries=[],
        status="queued",
        consensus_summary={},
        search_local=payload.search_local,
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    from app.worker import verify_claim_task

    verify_claim_task.delay(run.id)
    return _serialize_run(run)


@router.post("/batch")
async def batch_verify_claims(
    project_id: int | None = Form(None),
    search_local: bool = Form(True),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    raw = (await file.read()).decode("utf-8", errors="ignore")
    reader = csv.reader(io.StringIO(raw))
    claims: list[str] = []
    for idx, row in enumerate(reader):
        if not row:
            continue
        text = row[0].strip()
        if idx == 0 and text.lower() in ("claim", "claim_text", "question"):
            continue
        if text:
            claims.append(text)

    runs: list[ClaimRun] = []
    for c in claims[:50]:
        run = ClaimRun(
            project_id=project_id,
            claim_text=c,
            expanded_queries=[],
            status="queued",
            consensus_summary={},
            search_local=search_local,
        )
        db.add(run)
        runs.append(run)
    await db.commit()

    from app.worker import verify_claim_task

    for r in runs:
        await db.refresh(r)
        verify_claim_task.delay(r.id)

    return {"queued": len(runs), "claim_run_ids": [r.id for r in runs]}


@router.get("/claims")
async def list_claim_runs(
    project_id: int | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(ClaimRun).order_by(ClaimRun.created_at.desc())
    if project_id is not None:
        stmt = stmt.where((ClaimRun.project_id == project_id) | (ClaimRun.project_id.is_(None)))
    rows = (await db.execute(stmt.limit(50))).scalars().all()
    return [_serialize_run(r) for r in rows]


@router.get("/claims/{claim_id}")
async def get_claim_run(claim_id: int, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    run = (await db.execute(select(ClaimRun).where(ClaimRun.id == claim_id))).scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Claim run not found")
    evidences = (
        await db.execute(
            select(ClaimEvidence)
            .where(ClaimEvidence.claim_run_id == claim_id)
            .order_by(ClaimEvidence.confidence.desc(), ClaimEvidence.citation_count.desc())
        )
    ).scalars().all()
    return _serialize_run(run, list(evidences))


@router.get("/claims/{claim_id}/export")
async def export_claim_run(
    claim_id: int,
    format: str = Query("csv", pattern="^(csv|json|md)$"),
    db: AsyncSession = Depends(get_db),
) -> Response:
    data = await get_claim_run(claim_id, db)
    if format == "json":
        return Response(
            content=json.dumps(data, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=claim_{claim_id}.json"},
        )
    if format == "md":
        s = data["consensus_summary"]
        lines = [
            f"# Claim Verification: {data['claim_text']}",
            "",
            f"- **Status:** {data['status']}",
            f"- **Consensus:** Yes {s.get('yes_pct', 0)}% ({s.get('yes_count', 0)}) | "
            f"Mixed {s.get('mixed_pct', 0)}% ({s.get('mixed_count', 0)}) | "
            f"No {s.get('no_pct', 0)}% ({s.get('no_count', 0)})",
            f"- **Quality-Weighted Score:** {s.get('weighted_score', 0)}%",
            "",
            "## Evidence",
            "",
        ]
        for ev in data["evidences"]:
            badge = "Verified Quote" if ev["quote_verified"] else "Unverified Quote"
            lines.append(f"### [{ev['stance']}] {ev['title']} ({ev['year'] or 'n.d.'})")
            lines.append(f"- **Study Design:** {ev['study_design']} | **Citations:** {ev['citation_count']} | **{badge}**")
            if ev["verbatim_quote"]:
                lines.append(f"> \"{ev['verbatim_quote']}\"")
            if ev["reasoning"]:
                lines.append(f"- **Reasoning:** {ev['reasoning']}")
            if ev["url"]:
                lines.append(f"- **Link:** {ev['url']}")
            lines.append("")
        return Response(
            content="\n".join(lines),
            media_type="text/markdown",
            headers={"Content-Disposition": f"attachment; filename=claim_{claim_id}.md"},
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["stance", "study_design", "title", "year", "citation_count", "confidence", "quote_verified", "verbatim_quote", "reasoning", "url"]
    )
    for ev in data["evidences"]:
        writer.writerow([
            ev["stance"],
            ev["study_design"],
            ev["title"],
            ev["year"],
            ev["citation_count"],
            ev["confidence"],
            ev["quote_verified"],
            ev["verbatim_quote"],
            ev["reasoning"],
            ev["url"] or "",
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=claim_{claim_id}.csv"},
    )


@router.post("/evidences/{evidence_id}/save")
async def save_evidence_to_project(
    evidence_id: int,
    project_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    ev = (
        await db.execute(select(ClaimEvidence).where(ClaimEvidence.id == evidence_id))
    ).scalar_one_or_none()
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence not found")

    doi = normalize_doi(ev.external_id) if ev.external_id and "10." in ev.external_id else None
    paper = Paper(
        project_id=project_id,
        title=ev.title,
        abstract=ev.abstract_text,
        authors=ev.authors,
        year=ev.year,
        doi=doi,
        normalized_doi=doi,
        citation_count=ev.citation_count,
        open_access_url=ev.url,
        source="claim_save",
    )
    db.add(paper)
    await db.flush()
    db.add(Screening(project_id=project_id, paper_id=paper.id, stage="stage1", decision="pending"))
    ev.paper_id = paper.id
    await db.commit()
    return {"saved": True, "paper_id": paper.id}
