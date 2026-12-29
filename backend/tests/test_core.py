from types import SimpleNamespace

from app.bibliometrics.graph import build_bibliometric_network
from app.core.security import decrypt_secret, encrypt_secret
from app.discovery.dedup import is_duplicate, normalize_doi
from app.discovery.parsers import parse_bibtex, parse_ris
from app.verification.pipeline import compute_consensus_summary, verify_verbatim_quote


def test_dedup_and_doi_normalization():
    assert normalize_doi("https://doi.org/10.1038/s41586-020-2649-2.") == "10.1038/s41586-020-2649-2"
    existing = [SimpleNamespace(title="Intermittent Fasting and Metabolic Health", normalized_doi="10.1000/xyz")]
    assert is_duplicate("Different Title", "https://dx.doi.org/10.1000/xyz", existing) is True
    assert is_duplicate("Intermittent fasting and metabolic health!", None, existing) is True
    assert is_duplicate("Completely Unrelated Quantum Physics", None, existing) is False


def test_ris_and_bibtex_parsers():
    ris = """TY  - JOUR
TI  - Creatine and Cognition
AU  - Doe, Jane
PY  - 2023
DO  - 10.1234/creatine.2023
AB  - Creatine improves short-term memory in older adults.
ER  -"""
    entries = parse_ris(ris)
    assert len(entries) == 1
    assert entries[0]["title"] == "Creatine and Cognition"
    assert entries[0]["year"] == 2023

    bib = """@article{doe2023,
  title={Creatine and Cognition},
  author={Jane Doe and John Smith},
  year={2023},
  doi={10.1234/creatine.2023}
}"""
    bib_entries = parse_bibtex(bib)
    assert len(bib_entries) == 1
    assert len(bib_entries[0]["authors"]) == 2


def test_quote_verification_and_consensus_meter():
    abstract = "In this randomized controlled trial, creatine supplementation significantly improved working memory."
    assert verify_verbatim_quote("creatine supplementation significantly improved working memory", abstract) is True
    assert verify_verbatim_quote("this quote does not exist anywhere", abstract) is False

    summary = compute_consensus_summary([
        {"stance": "SUPPORTS", "study_design": "RCT", "citation_count": 50, "confidence": 0.9},
        {"stance": "MIXED", "study_design": "Observational", "citation_count": 10, "confidence": 0.7},
        {"stance": "REFUTES", "study_design": "Other", "citation_count": 2, "confidence": 0.5},
    ])
    assert summary["yes_count"] == 1
    assert summary["mixed_count"] == 1
    assert summary["no_count"] == 1
    assert summary["weighted_yes_pct"] > summary["yes_pct"]


def test_bibliometric_network():
    papers = [
        SimpleNamespace(
            id=1, title="Paper A", year=2022, citation_count=10,
            openalex_id="W1", semantic_scholar_id=None, normalized_doi="10.1/a",
            authors=["Alice", "Bob"], keywords=["AI", "NLP"], references=["W2"]
        ),
        SimpleNamespace(
            id=2, title="Paper B", year=2021, citation_count=20,
            openalex_id="W2", semantic_scholar_id=None, normalized_doi="10.1/b",
            authors=["Bob", "Carol"], keywords=["NLP", "RAG"], references=[]
        ),
    ]
    net = build_bibliometric_network(papers, "citation")
    assert net["node_count"] == 2
    assert net["edge_count"] == 1


def test_fernet_encryption():
    secret = "sk-test-1234567890"
    enc = encrypt_secret(secret)
    assert enc != secret
    assert decrypt_secret(enc) == secret
