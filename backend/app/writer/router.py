from typing import Any
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db
from app.core.llm_client import AsyncLLMClient, get_active_llm_config_async
from app.discovery.dedup import normalize_doi
from app.models.models import Chunk, Paper

router = APIRouter(prefix="/writer", tags=["writer"])


class GrammarCheckRequest(BaseModel):
    text: str


class RewriteRequest(BaseModel):
    text: str
    mode: str = "Formal Academic"  # Concise | Formal Academic | Paraphrase | Improve Flow


class CitationFinderRequest(BaseModel):
    project_id: int
    claim_text: str
    top_k: int = 6


class VerifyDoiRequest(BaseModel):
    doi: str
    style: str = "APA"  # APA | IEEE | Chicago | Vancouver


@router.post("/check")
async def check_grammar_and_tone(
    payload: GrammarCheckRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    settings = get_settings()
    # Try LanguageTool if "full" profile is running
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.post(
                f"{settings.LANGUAGETOOL_URL}/v2/check",
                data={"text": payload.text, "language": "en-US"},
            )
            if resp.status_code == 200:
                matches = resp.json().get("matches", [])
                return {
                    "engine": "languagetool",
                    "suggestions": [
                        {
                            "issue": m.get("message", ""),
                            "severity": "grammar",
                            "excerpt": payload.text[m["offset"] : m["offset"] + m["length"]],
                            "replacement": (m.get("replacements") or [{}])[0].get("value", ""),
                        }
                        for m in matches[:15]
                    ],
                }
    except Exception:
        pass

    cfg = await get_active_llm_config_async(db)
    if not cfg.api_key:
        raise HTTPException(status_code=400, detail="LLM API key not configured in Settings.")

    llm = AsyncLLMClient(cfg)
    res = await llm.chat_json(
        [
            {
                "role": "system",
                "content": (
                    "You are an academic copyeditor. Analyze the text for grammar, spelling, clarity, and academic tone. "
                    "Return JSON: {\"suggestions\": [{\"issue\": str, \"severity\": \"grammar\"|\"spelling\"|\"tone\", "
                    "\"excerpt\": str, \"replacement\": str}]}"
                ),
            },
            {"role": "user", "content": payload.text},
        ],
        temperature=0.1,
    )
    return {"engine": "llm", "suggestions": res.get("suggestions", [])}


@router.post("/rewrite")
async def rewrite_text(
    payload: RewriteRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    cfg = await get_active_llm_config_async(db)
    if not cfg.api_key:
        raise HTTPException(status_code=400, detail="LLM API key not configured in Settings.")

    llm = AsyncLLMClient(cfg)
    rewritten = await llm.chat_text(
        [
            {
                "role": "system",
                "content": (
                    f"You are an expert academic editor. Rewrite the user's text in '{payload.mode}' style. "
                    "Preserve all factual claims and citations. Return only the rewritten text."
                ),
            },
            {"role": "user", "content": payload.text},
        ]
    )
    return {"mode": payload.mode, "rewritten": rewritten}


@router.post("/citation-finder")
async def citation_finder(
    payload: CitationFinderRequest, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    cfg = await get_active_llm_config_async(db)
    matches: list[dict[str, Any]] = []

    if cfg.api_key:
        try:
            llm = AsyncLLMClient(cfg)
            q_vec = (await llm.embed_texts([payload.claim_text]))[0]
            dist = Chunk.embedding.cosine_distance(q_vec).label("distance")
            stmt = (
                select(Chunk, Paper, dist)
                .join(Paper, Paper.id == Chunk.paper_id)
                .where(Chunk.project_id == payload.project_id, Chunk.embedding.is_not(None))
                .order_by(dist.asc())
                .limit(payload.top_k)
            )
            rows = (await db.execute(stmt)).all()
            for ch, paper, d in rows:
                matches.append(
                    {
                        "chunk_id": ch.id,
                        "paper_id": paper.id,
                        "title": paper.title,
                        "authors": paper.authors,
                        "year": paper.year,
                        "doi": paper.doi,
                        "page_number": ch.page_number,
                        "content": ch.content,
                        "score": round(max(0.0, 1.0 - float(d)), 3),
                    }
                )
        except Exception:
            matches = []

    if not matches:
        # Full-text search fallback
        ts_query = func.plainto_tsquery("english", payload.claim_text)
        rank = func.ts_rank(func.to_tsvector("english", Chunk.content), ts_query).label("rank")
        stmt = (
            select(Chunk, Paper, rank)
            .join(Paper, Paper.id == Chunk.paper_id)
            .where(
                Chunk.project_id == payload.project_id,
                func.to_tsvector("english", Chunk.content).op("@@")(ts_query),
            )
            .order_by(rank.desc())
            .limit(payload.top_k)
        )
        rows = (await db.execute(stmt)).all()
        for ch, paper, r in rows:
            matches.append(
                {
                    "chunk_id": ch.id,
                    "paper_id": paper.id,
                    "title": paper.title,
                    "authors": paper.authors,
                    "year": paper.year,
                    "doi": paper.doi,
                    "page_number": ch.page_number,
                    "content": ch.content,
                    "score": round(float(r), 3),
                }
            )

    return {"claim_text": payload.claim_text, "matches": matches}


def _format_citation(meta: dict[str, Any], style: str) -> str:
    authors = meta.get("authors") or ["Unknown Author"]
    year = meta.get("year") or "n.d."
    title = meta.get("title") or "Untitled"
    venue = meta.get("venue") or ""
    doi = meta.get("doi") or ""

    if len(authors) > 3:
        author_str = f"{authors[0]} et al."
    else:
        author_str = ", ".join(authors)

    style_u = style.upper()
    if style_u == "IEEE":
        return f"{author_str}, \"{title},\" {venue}, {year}. doi: {doi}."
    if style_u == "CHICAGO":
        return f"{author_str}. {year}. \"{title}.\" {venue}. https://doi.org/{doi}."
    if style_u == "VANCOUVER":
        return f"{author_str}. {title}. {venue}. {year}. doi:{doi}."
    # Default APA
    return f"{author_str} ({year}). {title}. {venue}. https://doi.org/{doi}"


@router.post("/verify-doi")
async def verify_doi(payload: VerifyDoiRequest) -> dict[str, Any]:
    settings = get_settings()
    doi = normalize_doi(payload.doi)
    if not doi:
        raise HTTPException(status_code=400, detail="Invalid DOI")

    url = f"https://api.crossref.org/works/{doi}"
    headers = {"User-Agent": f"ResearchHub/1.0 (mailto:{settings.CROSSREF_MAILTO})"}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                return {"valid": False, "doi": doi, "error": f"CrossRef returned HTTP {resp.status_code}"}
            msg = resp.json().get("message", {})
    except Exception as exc:
        return {"valid": False, "doi": doi, "error": str(exc)}

    title = (msg.get("title") or ["Untitled"])[0]
    authors = [
        f"{a.get('family', '')}, {a.get('given', '')}".strip(", ")
        for a in (msg.get("author") or [])
    ]
    issued = (msg.get("issued") or {}).get("date-parts") or [[None]]
    year = issued[0][0] if issued and issued[0] else None
    venue = (msg.get("container-title") or [""])[0]

    meta = {
        "valid": True,
        "doi": doi,
        "title": title,
        "authors": authors,
        "year": year,
        "venue": venue,
    }
    meta["formatted"] = _format_citation(meta, payload.style)
    meta["style"] = payload.style
    return meta
