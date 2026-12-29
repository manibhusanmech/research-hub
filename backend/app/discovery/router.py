import asyncio
import os
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.discovery.clients import (
    deduplicate_results,
    search_openalex_async,
    search_semantic_scholar_async,
)
from app.discovery.dedup import is_duplicate, normalize_doi
from app.discovery.parsers import extract_pdf_pages, parse_bibtex, parse_ris
from app.models.models import Chunk, Paper, Screening

router = APIRouter(prefix="/discovery", tags=["discovery"])


class PaperImportItem(BaseModel):
    title: str
    abstract: str = ""
    authors: list[str] = []
    year: int | None = None
    doi: str | None = None
    openalex_id: str | None = None
    semantic_scholar_id: str | None = None
    venue: str | None = None
    citation_count: int = 0
    open_access_url: str | None = None
    source: str = "openalex"
    keywords: list[str] = []
    references: list[str] = []


class ImportPapersRequest(BaseModel):
    project_id: int
    papers: list[PaperImportItem]


async def _insert_papers_with_dedup(
    db: AsyncSession, project_id: int, items: list[dict[str, Any]]
) -> tuple[list[Paper], int]:
    existing = (
        await db.execute(select(Paper).where(Paper.project_id == project_id))
    ).scalars().all()
    existing_list = list(existing)

    added: list[Paper] = []
    skipped = 0
    for item in items:
        if is_duplicate(item.get("title", ""), item.get("doi"), existing_list):
            skipped += 1
            continue
        doi = normalize_doi(item.get("doi"))
        paper = Paper(
            project_id=project_id,
            title=item.get("title", "Untitled")[:2000],
            abstract=item.get("abstract") or "",
            authors=item.get("authors") or [],
            year=item.get("year"),
            doi=doi,
            normalized_doi=doi,
            openalex_id=item.get("openalex_id"),
            semantic_scholar_id=item.get("semantic_scholar_id"),
            venue=item.get("venue"),
            citation_count=item.get("citation_count") or 0,
            open_access_url=item.get("open_access_url"),
            source=item.get("source") or "manual",
            keywords=item.get("keywords") or [],
            references=item.get("references") or [],
        )
        db.add(paper)
        await db.flush()

        db.add(
            Screening(
                project_id=project_id,
                paper_id=paper.id,
                stage="stage1",
                decision="pending",
            )
        )
        if paper.abstract:
            db.add(
                Chunk(
                    paper_id=paper.id,
                    project_id=project_id,
                    chunk_index=0,
                    page_number=1,
                    content=f"{paper.title}\n\n{paper.abstract}",
                )
            )
        existing_list.append(paper)
        added.append(paper)

    await db.commit()
    for p in added:
        await db.refresh(p)

    # Queue background embedding generation
    if added:
        try:
            from app.worker import embed_project_chunks_task

            embed_project_chunks_task.delay(project_id, [p.id for p in added])
        except Exception:
            pass

    return added, skipped


@router.get("/search")
async def search_papers(
    q: str = Query(..., min_length=2),
    source: str = Query("both", pattern="^(both|openalex|semantic_scholar)$"),
    limit: int = Query(15, ge=1, le=50),
) -> dict[str, Any]:
    tasks = []
    if source in ("both", "openalex"):
        tasks.append(search_openalex_async(q, limit=limit))
    if source in ("both", "semantic_scholar"):
        tasks.append(search_semantic_scholar_async(q, limit=limit))

    results_lists = await asyncio.gather(*tasks, return_exceptions=True)
    combined: list[dict[str, Any]] = []
    for res in results_lists:
        if isinstance(res, list):
            combined.extend(res)

    deduped = deduplicate_results(combined)
    return {"query": q, "count": len(deduped), "results": deduped}


@router.post("/import")
async def import_papers(
    payload: ImportPapersRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    items = [p.model_dump() for p in payload.papers]
    added, skipped = await _insert_papers_with_dedup(db, payload.project_id, items)
    return {
        "imported": len(added),
        "duplicates_skipped": skipped,
        "paper_ids": [p.id for p in added],
    }


@router.post("/upload-ris")
async def upload_ris(
    project_id: int = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    raw = (await file.read()).decode("utf-8", errors="ignore")
    entries = parse_ris(raw)
    added, skipped = await _insert_papers_with_dedup(db, project_id, entries)
    return {"parsed": len(entries), "imported": len(added), "duplicates_skipped": skipped}


@router.post("/upload-bibtex")
async def upload_bibtex(
    project_id: int = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    raw = (await file.read()).decode("utf-8", errors="ignore")
    entries = parse_bibtex(raw)
    added, skipped = await _insert_papers_with_dedup(db, project_id, entries)
    return {"parsed": len(entries), "imported": len(added), "duplicates_skipped": skipped}


@router.post("/upload-pdf")
async def upload_pdf(
    project_id: int = Form(...),
    paper_id: int | None = Form(None),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    upload_dir = Path(settings.UPLOAD_DIR) / f"project_{project_id}"
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}_{os.path.basename(file.filename or 'paper.pdf')}"
    dest_path = upload_dir / safe_name

    content = await file.read()
    dest_path.write_bytes(content)

    meta, chunks = extract_pdf_pages(str(dest_path))

    if paper_id is not None:
        paper = (
            await db.execute(
                select(Paper).where(Paper.id == paper_id, Paper.project_id == project_id)
            )
        ).scalar_one_or_none()
        if not paper:
            raise HTTPException(status_code=404, detail="Paper not found")
        paper.pdf_path = str(dest_path)
    else:
        title = meta.get("title") or (file.filename or "Uploaded PDF").replace(".pdf", "")
        paper = Paper(
            project_id=project_id,
            title=title[:2000],
            abstract=meta.get("abstract") or "",
            authors=meta.get("authors") or [],
            pdf_path=str(dest_path),
            source="pdf",
        )
        db.add(paper)
        await db.flush()
        db.add(
            Screening(
                project_id=project_id,
                paper_id=paper.id,
                stage="stage1",
                decision="pending",
            )
        )

    for ch in chunks:
        db.add(
            Chunk(
                paper_id=paper.id,
                project_id=project_id,
                chunk_index=ch["chunk_index"],
                page_number=ch["page_number"],
                content=ch["content"],
            )
        )
    await db.commit()
    await db.refresh(paper)

    try:
        from app.worker import embed_project_chunks_task

        embed_project_chunks_task.delay(project_id, [paper.id])
    except Exception:
        pass

    return {
        "paper_id": paper.id,
        "title": paper.title,
        "chunks_created": len(chunks),
        "pdf_path": paper.pdf_path,
    }


@router.get("/papers")
async def list_project_papers(
    project_id: int = Query(...),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        await db.execute(
            select(Paper).where(Paper.project_id == project_id).order_by(Paper.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": p.id,
            "project_id": p.project_id,
            "title": p.title,
            "abstract": p.abstract,
            "authors": p.authors,
            "year": p.year,
            "doi": p.doi,
            "openalex_id": p.openalex_id,
            "semantic_scholar_id": p.semantic_scholar_id,
            "venue": p.venue,
            "citation_count": p.citation_count,
            "open_access_url": p.open_access_url,
            "has_pdf": bool(p.pdf_path),
            "source": p.source,
            "keywords": p.keywords,
            "created_at": p.created_at.isoformat(),
        }
        for p in rows
    ]


@router.delete("/papers/{paper_id}")
async def delete_paper(paper_id: int, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    paper = (await db.execute(select(Paper).where(Paper.id == paper_id))).scalar_one_or_none()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    await db.delete(paper)
    await db.commit()
    return {"deleted": True, "paper_id": paper_id}


@router.get("/papers/{paper_id}/pdf")
async def get_paper_pdf(paper_id: int, db: AsyncSession = Depends(get_db)) -> FileResponse:
    paper = (await db.execute(select(Paper).where(Paper.id == paper_id))).scalar_one_or_none()
    if not paper or not paper.pdf_path or not os.path.exists(paper.pdf_path):
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(paper.pdf_path, media_type="application/pdf", filename=f"paper_{paper_id}.pdf")
