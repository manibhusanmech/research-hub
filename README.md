# ResearchHub

A self-hosted, single-app Dockerized academic research platform unifying **Bango**, **Elicit**, **ResearchRabbit**, **Paperpal**, **Mermaid**, and **Consensus-style Claim Verification**—powered by any **OpenAI-compatible API**.

## Architecture & Storage Efficiency (10–15 GB Cap)
- **Zero Local LLM Weights:** No Ollama or vLLM containers. All AI tasks use your configured OpenAI-compatible API (OpenAI, OpenRouter, Gemini, Groq, DeepSeek, etc.).
- **Zero Bulk Datasets:** Papers, abstracts, and citation metadata are fetched live from **OpenAlex** and **Semantic Scholar Graph API**. Only user-curated projects, metadata, verbatim quotes, extracted tables, and uploaded PDFs are persisted in PostgreSQL (`pgvector`).
- **Lean Default Stack:** Uses `PyMuPDF` for PDF parsing and your LLM API for grammar/style checking. Optional `grobid` and `languagetool` containers are gated behind `--profile full`.

## Quick Start

```bash
cp .env.example .env
# Optional: set ENCRYPTION_KEY and LLM_API_KEY in .env (or configure in Tab 7 UI)
docker compose up -d --build
```

- **Frontend:** http://localhost:3000
- **Backend API Docs:** http://localhost:8000/docs

### Optional Full Profile (GROBID + LanguageTool)
```bash
docker compose --profile full up -d
```

## 7 Unified Modules
1. **Discover & Network:** Live OpenAlex + Semantic Scholar search, RIS/BibTeX/PDF import, DOI & fuzzy title deduplication, and Cytoscape.js bibliometric networks (`citation`, `coauthorship`, `cocitation`, `keyword`).
2. **Screen & Extract:** Two-stage AI screening (`Include` / `Exclude` / `Maybe`) + Elicit-style configurable JSON extraction table with verbatim quotes and page numbers.
3. **Verify Claims (Consensus Meter):** Query expansion, live web + local `pgvector` retrieval, stance classification, programmatic verbatim quote anti-hallucination check, quality-weighted Consensus Meter, and batch CSV verification.
4. **Write & Verify:** Academic grammar/tone check, AI rewriting, `pgvector` Citation Finder, one-click **Verify Claim** hook, and CrossRef DOI validation + formatting.
5. **Wiki & RAG Chat:** Obsidian-style Markdown synthesis notes (`[[wikilinks]]`, `[^paper-id]`) + Hybrid RAG chat (`pgvector` + PostgreSQL FTS).
6. **Diagrams & PRISMA:** Live Mermaid.js split-pane editor with SVG/PNG export and one-click PRISMA 2020 flowchart generation.
7. **LLM Gateway Settings:** Fernet-encrypted API key storage, provider presets, and **Test Connection**.
