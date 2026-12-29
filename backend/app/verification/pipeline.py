import math
import re
from typing import Any

from app.core.llm_client import SyncLLMClient
from app.discovery.clients import (
    deduplicate_results,
    search_openalex_sync,
    search_semantic_scholar_sync,
)

STUDY_DESIGN_WEIGHTS = {
    "Meta-Analysis": 3.0,
    "Systematic Review": 2.5,
    "RCT": 2.2,
    "Observational": 1.4,
    "Review": 1.2,
    "Other": 1.0,
}


def normalize_for_quote_check(text: str) -> str:
    if not text:
        return ""
    t = text.lower()
    t = re.sub(r"[\u2018\u2019\u201c\u201d\"'`]", "", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip(" .,;:-")


def verify_verbatim_quote(quote: str, source_text: str) -> bool:
    q = normalize_for_quote_check(quote)
    s = normalize_for_quote_check(source_text)
    if len(q) < 12 or not s:
        return False
    return q in s


def compute_consensus_summary(evidences: list[dict[str, Any]]) -> dict[str, Any]:
    yes_count = sum(1 for e in evidences if e["stance"] == "SUPPORTS")
    mixed_count = sum(1 for e in evidences if e["stance"] == "MIXED")
    no_count = sum(1 for e in evidences if e["stance"] == "REFUTES")
    nei_count = sum(1 for e in evidences if e["stance"] == "NOT_ENOUGH_INFO")

    decided = yes_count + mixed_count + no_count
    if decided > 0:
        yes_pct = round(yes_count * 100.0 / decided, 1)
        mixed_pct = round(mixed_count * 100.0 / decided, 1)
        no_pct = round(no_count * 100.0 / decided, 1)
    else:
        yes_pct = mixed_pct = no_pct = 0.0

    # Quality-weighted calculation
    w_yes = w_mixed = w_no = 0.0
    for e in evidences:
        if e["stance"] not in ("SUPPORTS", "MIXED", "REFUTES"):
            continue
        design_w = STUDY_DESIGN_WEIGHTS.get(e.get("study_design", "Other"), 1.0)
        cit_w = 1.0 + 0.15 * math.log1p(max(0, e.get("citation_count") or 0))
        conf_w = max(0.2, float(e.get("confidence") or 0.5))
        w = design_w * cit_w * conf_w
        if e["stance"] == "SUPPORTS":
            w_yes += w
        elif e["stance"] == "MIXED":
            w_mixed += w
        elif e["stance"] == "REFUTES":
            w_no += w

    w_total = w_yes + w_mixed + w_no
    if w_total > 0:
        w_yes_pct = round(w_yes * 100.0 / w_total, 1)
        w_mixed_pct = round(w_mixed * 100.0 / w_total, 1)
        w_no_pct = round(w_no * 100.0 / w_total, 1)
        weighted_score = round((w_yes + 0.5 * w_mixed) * 100.0 / w_total, 1)
    else:
        w_yes_pct = w_mixed_pct = w_no_pct = weighted_score = 0.0

    return {
        "yes_count": yes_count,
        "mixed_count": mixed_count,
        "no_count": no_count,
        "not_enough_info_count": nei_count,
        "yes_pct": yes_pct,
        "mixed_pct": mixed_pct,
        "no_pct": no_pct,
        "weighted_score": weighted_score,
        "weighted_yes_pct": w_yes_pct,
        "weighted_mixed_pct": w_mixed_pct,
        "weighted_no_pct": w_no_pct,
    }


def expand_claim_queries(llm: SyncLLMClient, claim_text: str) -> list[str]:
    prompt = (
        "Convert the following research claim or question into 3 to 5 concise academic search queries "
        "suitable for OpenAlex and Semantic Scholar. Return JSON: {\"queries\": [\"...\"]}."
    )
    try:
        res = llm.chat_json(
            [
                {"role": "system", "content": "You are an expert academic search strategist. Output valid JSON only."},
                {"role": "user", "content": f"{prompt}\n\nClaim: {claim_text}"},
            ],
            temperature=0.2,
        )
        queries = [str(q).strip() for q in (res.get("queries") or []) if str(q).strip()]
        return queries[:5] if queries else [claim_text]
    except Exception:
        return [claim_text]


def fetch_live_candidates(queries: list[str], limit_per_query: int = 8) -> list[dict[str, Any]]:
    raw: list[dict[str, Any]] = []
    for q in queries[:4]:
        raw.extend(search_openalex_sync(q, limit=limit_per_query))
        raw.extend(search_semantic_scholar_sync(q, limit=limit_per_query))
    # Keep only items with abstracts
    with_abs = [r for r in raw if (r.get("abstract") or "").strip()]
    deduped = deduplicate_results(with_abs)
    return deduped[:25]


def classify_evidence_batch(
    llm: SyncLLMClient, claim_text: str, candidates: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    batch_size = 5
    for i in range(0, len(candidates), batch_size):
        batch = candidates[i : i + batch_size]
        items_payload = [
            {
                "idx": idx,
                "title": c.get("title", ""),
                "text": (c.get("abstract") or "")[:1800],
            }
            for idx, c in enumerate(batch)
        ]
        system_msg = (
            "You are an impartial scientific evidence evaluator. For each paper excerpt, evaluate its stance "
            "toward the user's claim. Return strict JSON: {\"evaluations\": [{\"idx\": int, "
            "\"stance\": \"SUPPORTS\"|\"REFUTES\"|\"MIXED\"|\"NOT_ENOUGH_INFO\", "
            "\"study_design\": \"Meta-Analysis\"|\"RCT\"|\"Systematic Review\"|\"Observational\"|\"Review\"|\"Other\", "
            "\"confidence\": float (0.0-1.0), "
            "\"verbatim_quote\": \"exact substring copied verbatim from the provided text\", "
            "\"reasoning\": \"1-2 sentence explanation\"}]}"
        )
        try:
            resp = llm.chat_json(
                [
                    {"role": "system", "content": system_msg},
                    {
                        "role": "user",
                        "content": f"Claim: {claim_text}\n\nCandidates:\n{items_payload}",
                    },
                ],
                temperature=0.1,
            )
            evals = resp.get("evaluations") or []
        except Exception:
            evals = []

        eval_by_idx = {e.get("idx"): e for e in evals if isinstance(e, dict)}
        for idx, cand in enumerate(batch):
            ev = eval_by_idx.get(idx, {})
            stance = str(ev.get("stance", "NOT_ENOUGH_INFO")).upper()
            if stance not in ("SUPPORTS", "REFUTES", "MIXED", "NOT_ENOUGH_INFO"):
                stance = "NOT_ENOUGH_INFO"
            design = str(ev.get("study_design", "Other"))
            if design not in STUDY_DESIGN_WEIGHTS:
                design = "Other"
            quote = str(ev.get("verbatim_quote", "")).strip()
            source_text = cand.get("abstract") or ""
            verified = verify_verbatim_quote(quote, source_text)

            results.append(
                {
                    "source_type": cand.get("source_type") or cand.get("source") or "openalex",
                    "paper_id": cand.get("paper_id"),
                    "external_id": cand.get("doi") or cand.get("openalex_id") or cand.get("semantic_scholar_id"),
                    "title": cand.get("title", "Untitled"),
                    "authors": cand.get("authors") or [],
                    "year": cand.get("year"),
                    "citation_count": cand.get("citation_count") or 0,
                    "study_design": design,
                    "stance": stance,
                    "confidence": float(ev.get("confidence", 0.5)),
                    "verbatim_quote": quote,
                    "quote_verified": verified,
                    "reasoning": str(ev.get("reasoning", "")).strip(),
                    "abstract_text": source_text,
                    "url": cand.get("url") or cand.get("open_access_url"),
                }
            )
    return results
