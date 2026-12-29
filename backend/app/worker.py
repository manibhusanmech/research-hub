from typing import Any
from celery import Celery
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SyncSessionLocal
from app.core.llm_client import SyncLLMClient, get_active_llm_config_sync
from app.discovery.clients import deduplicate_results
from app.models.models import (
    Chunk,
    ClaimEvidence,
    ClaimRun,
    Extraction,
    ExtractionColumn,
    Paper,
    Screening,
)
from app.verification.pipeline import (
    classify_evidence_batch,
    compute_consensus_summary,
    expand_claim_queries,
    fetch_live_candidates,
)

settings = get_settings()

celery_app = Celery(
    "researchhub",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
)


@celery_app.task(name="embed_project_chunks_task")
def embed_project_chunks_task(project_id: int, paper_ids: list[int] | None = None) -> dict[str, Any]:
    with SyncSessionLocal() as db:
        cfg = get_active_llm_config_sync(db)
        if not cfg.api_key:
            return {"embedded": 0, "skipped": "no_api_key"}
        llm = SyncLLMClient(cfg)

        stmt = select(Chunk).where(Chunk.project_id == project_id, Chunk.embedding.is_(None))
        if paper_ids:
            stmt = stmt.where(Chunk.paper_id.in_(paper_ids))
        chunks = db.execute(stmt).scalars().all()
        if not chunks:
            return {"embedded": 0}

        batch_size = 20
        total = 0
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            try:
                vecs = llm.embed_texts([c.content[:4000] for c in batch])
                for c, v in zip(batch, vecs):
                    c.embedding = v
                db.commit()
                total += len(batch)
            except Exception:
                db.rollback()
        return {"embedded": total}


@celery_app.task(name="screen_stage1_task")
def screen_stage1_task(project_id: int, inclusion_criteria: str) -> dict[str, Any]:
    with SyncSessionLocal() as db:
        cfg = get_active_llm_config_sync(db)
        if not cfg.api_key:
            return {"error": "No LLM API key configured"}
        llm = SyncLLMClient(cfg)

        rows = db.execute(
            select(Paper, Screening)
            .join(Screening, Screening.paper_id == Paper.id)
            .where(Paper.project_id == project_id, Screening.decision == "pending")
        ).all()

        processed = 0
        for paper, scr in rows:
            prompt = (
                f"Inclusion Criteria: {inclusion_criteria}\n\n"
                f"Title: {paper.title}\n"
                f"Abstract: {paper.abstract or 'No abstract available.'}\n\n"
                "Evaluate this paper for Stage 1 abstract screening. Return strict JSON: "
                "{\"decision\": \"Include\"|\"Exclude\"|\"Maybe\", \"reasoning\": \"1-2 sentences\", "
                "\"exclusion_reason\": \"short reason if Exclude else null\", \"tags\": [\"tag1\", \"tag2\"]}"
            )
            try:
                res = llm.chat_json(
                    [
                        {"role": "system", "content": "You are a systematic review screener. Output JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.1,
                )
                dec = str(res.get("decision", "Maybe"))
                if dec not in ("Include", "Exclude", "Maybe"):
                    dec = "Maybe"
                scr.stage = "stage1"
                scr.decision = dec
                scr.reasoning = str(res.get("reasoning", ""))
                scr.exclusion_reason = res.get("exclusion_reason")
                scr.tags = list(res.get("tags") or [])
                db.commit()
                processed += 1
            except Exception:
                db.rollback()
        return {"processed": processed}


@celery_app.task(name="screen_stage2_task")
def screen_stage2_task(project_id: int, inclusion_criteria: str) -> dict[str, Any]:
    with SyncSessionLocal() as db:
        cfg = get_active_llm_config_sync(db)
        if not cfg.api_key:
            return {"error": "No LLM API key configured"}
        llm = SyncLLMClient(cfg)

        rows = db.execute(
            select(Paper, Screening)
            .join(Screening, Screening.paper_id == Paper.id)
            .where(Paper.project_id == project_id, Screening.decision == "Maybe")
        ).all()

        processed = 0
        for paper, scr in rows:
            chunks = (
                db.execute(
                    select(Chunk)
                    .where(Chunk.paper_id == paper.id)
                    .order_by(Chunk.chunk_index.asc())
                    .limit(8)
                )
                .scalars()
                .all()
            )
            full_excerpt = "\n\n".join(
                f"[Page {c.page_number or 1}] {c.content}" for c in chunks
            ) or paper.abstract

            prompt = (
                f"Inclusion Criteria: {inclusion_criteria}\n\n"
                f"Title: {paper.title}\n"
                f"Full-Text Excerpts:\n{full_excerpt[:6000]}\n\n"
                "Make a final Stage 2 full-text screening decision. Return strict JSON: "
                "{\"decision\": \"Include\"|\"Exclude\", \"reasoning\": \"2 sentences\", "
                "\"exclusion_reason\": \"short reason if Exclude else null\", \"tags\": [\"tag1\"]}"
            )
            try:
                res = llm.chat_json(
                    [
                        {"role": "system", "content": "You are a systematic review full-text screener. Output JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.1,
                )
                dec = str(res.get("decision", "Exclude"))
                if dec not in ("Include", "Exclude"):
                    dec = "Exclude"
                scr.stage = "stage2"
                scr.decision = dec
                scr.reasoning = str(res.get("reasoning", ""))
                scr.exclusion_reason = res.get("exclusion_reason")
                scr.tags = list(res.get("tags") or [])
                db.commit()
                processed += 1
            except Exception:
                db.rollback()
        return {"processed": processed}


@celery_app.task(name="extract_table_task")
def extract_table_task(project_id: int, paper_ids: list[int] | None = None) -> dict[str, Any]:
    with SyncSessionLocal() as db:
        cfg = get_active_llm_config_sync(db)
        if not cfg.api_key:
            return {"error": "No LLM API key configured"}
        llm = SyncLLMClient(cfg)

        cols = (
            db.execute(
                select(ExtractionColumn)
                .where(ExtractionColumn.project_id == project_id)
                .order_by(ExtractionColumn.id.asc())
            )
            .scalars()
            .all()
        )
        if not cols:
            return {"error": "No extraction columns configured"}

        stmt = (
            select(Paper)
            .outerjoin(Screening, Screening.paper_id == Paper.id)
            .where(Paper.project_id == project_id)
        )
        if paper_ids:
            stmt = stmt.where(Paper.id.in_(paper_ids))
        else:
            stmt = stmt.where((Screening.decision == "Include") | (Screening.decision.is_(None)))

        papers = db.execute(stmt).scalars().all()
        col_specs = [{"name": c.name, "description": c.description} for c in cols]

        extracted_count = 0
        for paper in papers:
            chunks = (
                db.execute(
                    select(Chunk)
                    .where(Chunk.paper_id == paper.id)
                    .order_by(Chunk.chunk_index.asc())
                    .limit(10)
                )
                .scalars()
                .all()
            )
            text_body = "\n\n".join(
                f"[Page {c.page_number or 1}] {c.content}" for c in chunks
            ) or f"[Page 1] {paper.abstract}"

            prompt = (
                f"Paper Title: {paper.title}\n"
                f"Columns to extract: {col_specs}\n\n"
                f"Paper Text:\n{text_body[:7000]}\n\n"
                "Return strict JSON mapping each column name to an object with value, quote, and page_number: "
                "{\"extractions\": {\"<column_name>\": {\"value\": \"concise answer\", "
                "\"quote\": \"verbatim supporting quote\", \"page_number\": 1}}}"
            )
            try:
                res = llm.chat_json(
                    [
                        {"role": "system", "content": "You are an Elicit-style structured data extractor. Output JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.1,
                )
                ext_map = res.get("extractions") or {}
                # Replace previous extractions for this paper
                old_exts = (
                    db.execute(
                        select(Extraction).where(
                            Extraction.project_id == project_id, Extraction.paper_id == paper.id
                        )
                    )
                    .scalars()
                    .all()
                )
                for oe in old_exts:
                    db.delete(oe)

                for c in cols:
                    cell = ext_map.get(c.name) or {}
                    db.add(
                        Extraction(
                            project_id=project_id,
                            paper_id=paper.id,
                            column_name=c.name,
                            value=str(cell.get("value", "Not reported")),
                            quote=str(cell.get("quote", "")),
                            page_number=cell.get("page_number"),
                        )
                    )
                db.commit()
                extracted_count += 1
            except Exception:
                db.rollback()
        return {"extracted_papers": extracted_count}


@celery_app.task(name="verify_claim_task")
def verify_claim_task(claim_run_id: int) -> dict[str, Any]:
    with SyncSessionLocal() as db:
        run = db.execute(select(ClaimRun).where(ClaimRun.id == claim_run_id)).scalar_one_or_none()
        if not run:
            return {"error": "ClaimRun not found"}

        run.status = "running"
        db.commit()

        try:
            cfg = get_active_llm_config_sync(db)
            if not cfg.api_key:
                raise RuntimeError("No LLM API key configured in Settings (Tab 7).")
            llm = SyncLLMClient(cfg)

            # 1. Query expansion
            queries = expand_claim_queries(llm, run.claim_text)
            run.expanded_queries = queries
            db.commit()

            candidates: list[dict[str, Any]] = []

            # 2a. Local pgvector search if project selected
            if run.search_local and run.project_id:
                try:
                    q_vec = llm.embed_texts([run.claim_text])[0]
                    dist = Chunk.embedding.cosine_distance(q_vec).label("distance")
                    local_rows = db.execute(
                        select(Chunk, Paper, dist)
                        .join(Paper, Paper.id == Chunk.paper_id)
                        .where(Chunk.project_id == run.project_id, Chunk.embedding.is_not(None))
                        .order_by(dist.asc())
                        .limit(8)
                    ).all()
                    for ch, paper, _ in local_rows:
                        candidates.append(
                            {
                                "source_type": "local",
                                "paper_id": paper.id,
                                "doi": paper.doi,
                                "normalized_doi": paper.normalized_doi,
                                "title": paper.title,
                                "authors": paper.authors,
                                "year": paper.year,
                                "citation_count": paper.citation_count,
                                "abstract": ch.content,
                                "url": paper.open_access_url,
                            }
                        )
                except Exception:
                    pass

            # 2b. Live web search (OpenAlex + Semantic Scholar, abstracts only)
            live = fetch_live_candidates(queries, limit_per_query=6)
            candidates = deduplicate_results(candidates + live)[:25]

            # 3 & 4. Stance classification + programmatic quote verification
            evidences = classify_evidence_batch(llm, run.claim_text, candidates)

            for ev in evidences:
                db.add(
                    ClaimEvidence(
                        claim_run_id=run.id,
                        source_type=ev["source_type"],
                        paper_id=ev["paper_id"],
                        external_id=ev["external_id"],
                        title=ev["title"],
                        authors=ev["authors"],
                        year=ev["year"],
                        citation_count=ev["citation_count"],
                        study_design=ev["study_design"],
                        stance=ev["stance"],
                        confidence=ev["confidence"],
                        verbatim_quote=ev["verbatim_quote"],
                        quote_verified=ev["quote_verified"],
                        reasoning=ev["reasoning"],
                        abstract_text=ev["abstract_text"],
                        url=ev["url"],
                    )
                )

            # 5. Consensus meter calculation
            run.consensus_summary = compute_consensus_summary(evidences)
            run.status = "completed"
            db.commit()
            return {"status": "completed", "evidence_count": len(evidences)}

        except Exception as exc:
            db.rollback()
            run = db.execute(select(ClaimRun).where(ClaimRun.id == claim_run_id)).scalar_one_or_none()
            if run:
                run.status = "failed"
                run.error_message = str(exc)
                db.commit()
            return {"status": "failed", "error": str(exc)}
