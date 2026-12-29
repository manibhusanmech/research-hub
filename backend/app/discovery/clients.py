from typing import Any
import httpx

from app.core.config import get_settings
from app.discovery.dedup import normalize_doi, normalize_title
from rapidfuzz import fuzz


def _reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index:
        return ""
    positions: list[tuple[int, str]] = []
    for word, idxs in inverted_index.items():
        for idx in idxs:
            positions.append((idx, word))
    positions.sort(key=lambda x: x[0])
    return " ".join(w for _, w in positions)


def _parse_openalex_work(work: dict[str, Any]) -> dict[str, Any]:
    doi = normalize_doi(work.get("doi"))
    oa = work.get("open_access") or {}
    primary_loc = work.get("primary_location") or {}
    source_obj = primary_loc.get("source") or {}
    authors = [
        (a.get("author") or {}).get("display_name", "").strip()
        for a in (work.get("authorships") or [])
        if (a.get("author") or {}).get("display_name")
    ]
    concepts = [
        c.get("display_name", "")
        for c in (work.get("concepts") or [])[:6]
        if c.get("display_name")
    ]
    refs = [
        r.replace("https://openalex.org/", "")
        for r in (work.get("referenced_works") or [])[:30]
    ]
    return {
        "title": (work.get("title") or "Untitled").strip(),
        "abstract": _reconstruct_openalex_abstract(work.get("abstract_inverted_index")),
        "authors": authors,
        "year": work.get("publication_year"),
        "doi": doi,
        "normalized_doi": doi,
        "openalex_id": (work.get("id") or "").replace("https://openalex.org/", "") or None,
        "semantic_scholar_id": None,
        "venue": source_obj.get("display_name"),
        "citation_count": work.get("cited_by_count") or 0,
        "open_access_url": oa.get("oa_url") or primary_loc.get("pdf_url"),
        "source": "openalex",
        "keywords": concepts,
        "references": refs,
        "url": work.get("doi") or work.get("id"),
    }


def _parse_s2_paper(paper: dict[str, Any]) -> dict[str, Any]:
    ext_ids = paper.get("externalIds") or {}
    doi = normalize_doi(ext_ids.get("DOI"))
    oa_pdf = paper.get("openAccessPdf") or {}
    authors = [a.get("name", "").strip() for a in (paper.get("authors") or []) if a.get("name")]
    fields = paper.get("fieldsOfStudy") or []
    refs = [
        r.get("paperId")
        for r in (paper.get("references") or [])[:30]
        if isinstance(r, dict) and r.get("paperId")
    ]
    return {
        "title": (paper.get("title") or "Untitled").strip(),
        "abstract": (paper.get("abstract") or "").strip(),
        "authors": authors,
        "year": paper.get("year"),
        "doi": doi,
        "normalized_doi": doi,
        "openalex_id": None,
        "semantic_scholar_id": paper.get("paperId"),
        "venue": paper.get("venue") or None,
        "citation_count": paper.get("citationCount") or 0,
        "open_access_url": oa_pdf.get("url"),
        "source": "semantic_scholar",
        "keywords": fields,
        "references": refs,
        "url": paper.get("url") or (f"https://doi.org/{doi}" if doi else None),
    }


async def search_openalex_async(query: str, limit: int = 15) -> list[dict[str, Any]]:
    settings = get_settings()
    params = {
        "search": query,
        "per-page": min(limit, 50),
        "mailto": settings.OPENALEX_EMAIL,
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get("https://api.openalex.org/works", params=params)
            resp.raise_for_status()
            data = resp.json()
            return [_parse_openalex_work(w) for w in data.get("results", [])]
    except Exception:
        return []


async def search_semantic_scholar_async(query: str, limit: int = 15) -> list[dict[str, Any]]:
    settings = get_settings()
    headers = {}
    if settings.SEMANTIC_SCHOLAR_API_KEY:
        headers["x-api-key"] = settings.SEMANTIC_SCHOLAR_API_KEY
    params = {
        "query": query,
        "limit": min(limit, 50),
        "fields": "paperId,title,abstract,year,authors,citationCount,venue,externalIds,openAccessPdf,fieldsOfStudy,url",
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(
                "https://api.semanticscholar.org/graph/v1/paper/search",
                params=params,
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()
            return [_parse_s2_paper(p) for p in data.get("data", [])]
    except Exception:
        return []


def search_openalex_sync(query: str, limit: int = 15) -> list[dict[str, Any]]:
    settings = get_settings()
    params = {
        "search": query,
        "per-page": min(limit, 50),
        "mailto": settings.OPENALEX_EMAIL,
    }
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.get("https://api.openalex.org/works", params=params)
            resp.raise_for_status()
            data = resp.json()
            return [_parse_openalex_work(w) for w in data.get("results", [])]
    except Exception:
        return []


def search_semantic_scholar_sync(query: str, limit: int = 15) -> list[dict[str, Any]]:
    settings = get_settings()
    headers = {}
    if settings.SEMANTIC_SCHOLAR_API_KEY:
        headers["x-api-key"] = settings.SEMANTIC_SCHOLAR_API_KEY
    params = {
        "query": query,
        "limit": min(limit, 50),
        "fields": "paperId,title,abstract,year,authors,citationCount,venue,externalIds,openAccessPdf,fieldsOfStudy,url",
    }
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.get(
                "https://api.semanticscholar.org/graph/v1/paper/search",
                params=params,
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()
            return [_parse_s2_paper(p) for p in data.get("data", [])]
    except Exception:
        return []


def deduplicate_results(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unique: list[dict[str, Any]] = []
    seen_dois: set[str] = set()
    seen_titles: list[str] = []

    for item in items:
        doi = item.get("normalized_doi")
        norm_title = normalize_title(item.get("title", ""))
        if doi and doi in seen_dois:
            continue
        if norm_title and any(fuzz.token_sort_ratio(norm_title, t) >= 90 for t in seen_titles):
            continue
        if doi:
            seen_dois.add(doi)
        if norm_title:
            seen_titles.append(norm_title)
        unique.append(item)
    return unique
