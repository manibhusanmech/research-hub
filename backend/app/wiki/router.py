import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.llm_client import AsyncLLMClient, get_active_llm_config_async
from app.models.models import Chunk, Paper, Screening, WikiPage

router = APIRouter(prefix="/wiki", tags=["wiki"])


class WikiPageCreate(BaseModel):
    project_id: int
    title: str
    content: str = ""


class WikiPageUpdate(BaseModel):
    title: str | None = None
    content: str | None = None


class RagChatRequest(BaseModel):
    project_id: int
    query: str
    scope: str = "project"  # project | paper | tag
    paper_id: int | None = None
    tag: str | None = None


def _slugify(title: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", title.lower()).strip("-")
    return s or "note"


@router.get("/pages")
async def list_wiki_pages(
    project_id: int = Query(...), db: AsyncSession = Depends(get_db)
) -> list[dict[str, Any]]:
    rows = (
        await db.execute(
            select(WikiPage).where(WikiPage.project_id == project_id).order_by(WikiPage.updated_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": w.id,
            "project_id": w.project_id,
            "slug": w.slug,
            "title": w.title,
            "content": w.content,
            "updated_at": w.updated_at.isoformat(),
        }
        for w in rows
    ]


@router.post("/pages")
async def create_wiki_page(
    payload: WikiPageCreate, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    page = WikiPage(
        project_id=payload.project_id,
        slug=_slugify(payload.title),
        title=payload.title.strip(),
        content=payload.content,
    )
    db.add(page)
    await db.commit()
    await db.refresh(page)
    return {
        "id": page.id,
        "project_id": page.project_id,
        "slug": page.slug,
        "title": page.title,
        "content": page.content,
        "updated_at": page.updated_at.isoformat(),
    }


@router.put("/pages/{page_id}")
async def update_wiki_page(
    page_id: int, payload: WikiPageUpdate, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    page = (await db.execute(select(WikiPage).where(WikiPage.id == page_id))).scalar_one_or_none()
    if not page:
        raise HTTPException(status_code=404, detail="Wiki page not found")
    if payload.title is not None:
        page.title = payload.title.strip()
        page.slug = _slugify(page.title)
    if payload.content is not None:
        page.content = payload.content
    await db.commit()
    await db.refresh(page)
    return {
        "id": page.id,
        "project_id": page.project_id,
        "slug": page.slug,
        "title": page.title,
        "content": page.content,
        "updated_at": page.updated_at.isoformat(),
    }


@router.delete("/pages/{page_id}")
async def delete_wiki_page(page_id: int, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    page = (await db.execute(select(WikiPage).where(WikiPage.id == page_id))).scalar_one_or_none()
    if not page:
        raise HTTPException(status_code=404, detail="Wiki page not found")
    await db.delete(page)
    await db.commit()
    return {"deleted": True}


@router.post("/chat")
async def rag_chat(
    payload: RagChatRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    cfg = await get_active_llm_config_async(db)
    if not cfg.api_key:
        raise HTTPException(status_code=400, detail="LLM API key not configured in Settings.")
    llm = AsyncLLMClient(cfg)

    allowed_paper_ids: list[int] | None = None
    if payload.scope == "paper" and payload.paper_id:
        allowed_paper_ids = [payload.paper_id]
    elif payload.scope == "tag" and payload.tag:
        scrs = (
            await db.execute(select(Screening).where(Screening.project_id == payload.project_id))
        ).scalars().all()
        allowed_paper_ids = [s.paper_id for s in scrs if payload.tag in (s.tags or [])]
        if not allowed_paper_ids:
            return {"answer": f"No papers found with tag '{payload.tag}'.", "sources": []}

    # 1. Vector search
    sources_map: dict[int, dict[str, Any]] = {}
    try:
        q_vec = (await llm.embed_texts([payload.query]))[0]
        dist = Chunk.embedding.cosine_distance(q_vec).label("distance")
        stmt = (
            select(Chunk, Paper, dist)
            .join(Paper, Paper.id == Chunk.paper_id)
            .where(Chunk.project_id == payload.project_id, Chunk.embedding.is_not(None))
        )
        if allowed_paper_ids is not None:
            stmt = stmt.where(Chunk.paper_id.in_(allowed_paper_ids))
        rows = (await db.execute(stmt.order_by(dist.asc()).limit(6))).all()
        for ch, paper, d in rows:
            sources_map[ch.id] = {
                "chunk_id": ch.id,
                "paper_id": paper.id,
                "title": paper.title,
                "year": paper.year,
                "page_number": ch.page_number,
                "quote": ch.content[:400],
                "score": round(max(0.0, 1.0 - float(d)), 3),
            }
    except Exception:
        pass

    # 2. Full-text search (hybrid)
    ts_query = func.plainto_tsquery("english", payload.query)
    rank = func.ts_rank(func.to_tsvector("english", Chunk.content), ts_query).label("rank")
    fts_stmt = (
        select(Chunk, Paper, rank)
        .join(Paper, Paper.id == Chunk.paper_id)
        .where(
            Chunk.project_id == payload.project_id,
            func.to_tsvector("english", Chunk.content).op("@@")(ts_query),
        )
    )
    if allowed_paper_ids is not None:
        fts_stmt = fts_stmt.where(Chunk.paper_id.in_(allowed_paper_ids))
    fts_rows = (await db.execute(fts_stmt.order_by(rank.desc()).limit(5))).all()
    for ch, paper, r in fts_rows:
        if ch.id not in sources_map:
            sources_map[ch.id] = {
                "chunk_id": ch.id,
                "paper_id": paper.id,
                "title": paper.title,
                "year": paper.year,
                "page_number": ch.page_number,
                "quote": ch.content[:400],
                "score": round(float(r), 3),
            }

    sources = list(sources_map.values())[:8]
    if not sources:
        return {
            "answer": "No matching passages were found in the selected scope. Import papers or upload PDFs first.",
            "sources": [],
        }

    context_str = "\n\n".join(
        f"[Paper #{s['paper_id']} | {s['title']} ({s['year'] or 'n.d.'}), p.{s['page_number'] or 1}]:\n{s['quote']}"
        for s in sources
    )
    answer = await llm.chat_text(
        [
            {
                "role": "system",
                "content": (
                    "You are a research synthesis assistant. Answer the user's question using ONLY the provided "
                    "source excerpts. Cite sources inline using [^paper_id] notation."
                ),
            },
            {"role": "user", "content": f"Context:\n{context_str}\n\nQuestion: {payload.query}"},
        ]
    )
    return {"answer": answer, "sources": sources}
