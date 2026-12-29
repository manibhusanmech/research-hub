import re
from typing import Iterable, Protocol
from rapidfuzz import fuzz


class PaperLike(Protocol):
    title: str
    normalized_doi: str | None


def normalize_doi(doi: str | None) -> str | None:
    if not doi:
        return None
    d = doi.strip().lower()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    d = d.strip().rstrip(".")
    return d or None


def normalize_title(title: str | None) -> str:
    if not title:
        return ""
    t = title.lower().strip()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def is_duplicate(
    title: str,
    doi: str | None,
    existing: Iterable[PaperLike],
    title_threshold: int = 90,
) -> bool:
    norm_doi = normalize_doi(doi)
    norm_title = normalize_title(title)

    for item in existing:
        if norm_doi and item.normalized_doi and norm_doi == item.normalized_doi:
            return True
        if norm_title:
            existing_norm = normalize_title(item.title)
            if existing_norm and fuzz.token_sort_ratio(norm_title, existing_norm) >= title_threshold:
                return True
    return False
