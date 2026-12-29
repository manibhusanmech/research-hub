import re
from typing import Any
import bibtexparser
import pymupdf

from app.discovery.dedup import normalize_doi


def parse_ris(content: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] = {"authors": [], "keywords": []}

    for raw_line in content.splitlines():
        line = raw_line.rstrip()
        if not line:
            continue
        m = re.match(r"^([A-Z0-9]{2})\s{1,2}-\s?(.*)$", line)
        if not m:
            continue
        tag, val = m.group(1), m.group(2).strip()
        if tag == "TY":
            current = {"authors": [], "keywords": [], "source": "ris"}
        elif tag in ("TI", "T1"):
            current["title"] = val
        elif tag in ("AB", "N2"):
            current["abstract"] = val
        elif tag in ("AU", "A1"):
            current["authors"].append(val)
        elif tag in ("PY", "Y1"):
            ym = re.search(r"(\d{4})", val)
            if ym:
                current["year"] = int(ym.group(1))
        elif tag == "DO":
            doi = normalize_doi(val)
            current["doi"] = doi
            current["normalized_doi"] = doi
        elif tag in ("JO", "JF", "T2"):
            current.setdefault("venue", val)
        elif tag == "KW":
            current["keywords"].append(val)
        elif tag == "UR":
            current["open_access_url"] = val
        elif tag == "ER":
            if current.get("title"):
                current.setdefault("abstract", "")
                entries.append(current)
            current = {"authors": [], "keywords": []}

    if current.get("title"):
        current.setdefault("abstract", "")
        entries.append(current)
    return entries


def parse_bibtex(content: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    if hasattr(bibtexparser, "parse_string"):
        library = bibtexparser.parse_string(content)
        raw_entries = [
            {k: v.value for k, v in e.fields_dict.items()} for e in library.entries
        ]
    else:
        raw_entries = bibtexparser.loads(content).entries

    for entry in raw_entries:
        title = re.sub(r"[{}]", "", str(entry.get("title", ""))).strip()
        if not title:
            continue
        raw_authors = str(entry.get("author", ""))
        authors = [a.strip() for a in re.split(r"\s+and\s+", raw_authors) if a.strip()]
        year = None
        if entry.get("year"):
            ym = re.search(r"(\d{4})", str(entry["year"]))
            if ym:
                year = int(ym.group(1))
        doi = normalize_doi(str(entry.get("doi")) if entry.get("doi") else None)
        kw_raw = str(entry.get("keywords", ""))
        keywords = [k.strip() for k in re.split(r"[,;]", kw_raw) if k.strip()]
        entries.append(
            {
                "title": title,
                "abstract": re.sub(r"[{}]", "", str(entry.get("abstract", ""))).strip(),
                "authors": authors,
                "year": year,
                "doi": doi,
                "normalized_doi": doi,
                "venue": entry.get("journal") or entry.get("booktitle"),
                "open_access_url": entry.get("url"),
                "keywords": keywords,
                "source": "bibtex",
            }
        )
    return entries


def extract_pdf_pages(pdf_path: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Extract metadata and page-level text chunks using PyMuPDF."""
    doc = pymupdf.open(pdf_path)
    meta = doc.metadata or {}
    pages: list[dict[str, Any]] = []
    full_first_page = ""
    for i, page in enumerate(doc):
        text = page.get_text("text") or ""
        text = re.sub(r"\s+\n", "\n", text).strip()
        if i == 0:
            full_first_page = text
        if text:
            pages.append({"page_number": i + 1, "text": text})
    doc.close()

    inferred_title = (meta.get("title") or "").strip()
    if not inferred_title and full_first_page:
        first_lines = [ln.strip() for ln in full_first_page.splitlines() if len(ln.strip()) > 10]
        if first_lines:
            inferred_title = first_lines[0][:250]

    chunks = chunk_pages(pages)
    return {
        "title": inferred_title,
        "authors": [a.strip() for a in (meta.get("author") or "").split(",") if a.strip()],
        "abstract": full_first_page[:1500] if full_first_page else "",
    }, chunks


def chunk_pages(
    pages: list[dict[str, Any]], chunk_size: int = 1000, overlap: int = 150
) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    idx = 0
    for page in pages:
        pno = page["page_number"]
        text = page["text"]
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            piece = text[start:end].strip()
            if piece:
                chunks.append(
                    {
                        "chunk_index": idx,
                        "page_number": pno,
                        "content": piece,
                    }
                )
                idx += 1
            if end == len(text):
                break
            start = max(end - overlap, start + 1)
    return chunks
