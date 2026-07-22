# Plant Brain — Industrial Knowledge Intelligence (PS-8 prototype)

A working React + FastAPI prototype of the ingestion → knowledge graph → RAG copilot
architecture. Upload a real PDF and it is actually parsed, chunked, entity-extracted,
graphed, and made queryable — nothing here is scripted or faked.

## What's real vs. what's a stand-in

| Piece | This prototype | Production swap |
|---|---|---|
| PDF parsing | `pypdf` text extraction, page-by-page | add `unstructured` + `pytesseract` for scanned/layout-heavy docs |
| Chunking | word-based sliding window, page number kept per chunk | same approach scales fine |
| Embeddings / retrieval | **TF-IDF + cosine similarity** (scikit-learn) — a real, working index, just not neural | `sentence-transformers` embeddings + **Qdrant** or **pgvector** |
| Entity extraction | regex patterns for equipment tags (`P-104`), work orders (`WO-2650`), dates, people | LLM structured-extraction call, or a fine-tuned NER model |
| Knowledge graph | in-memory Python graph (nodes/edges), sentence-level co-occurrence for relations | **Neo4j** — node/edge shapes here map directly onto Cypher `CREATE` |
| Citations | model tags claims with `[[cite:chunk_id]]`; the **server** resolves the doc/page from its own metadata — the model never gets to state a page number itself | same design carries over unchanged |
| LLM | live call to the Anthropic API (`claude-sonnet-5` by default) | same |

This split exists because the sandbox this was built in has no internet access to
download an embedding model or run Qdrant/Neo4j servers — so every "swap for production"
item above is a deliberate interface-compatible substitution, not a missing feature.

## Run it

### 1. Backend (FastAPI)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...     # required for the copilot to answer
# optional: export ANTHROPIC_MODEL=claude-sonnet-5

uvicorn app.main:app --reload --port 8000
```

Without `ANTHROPIC_API_KEY` set, upload/search/graph all still work — the `/api/ask`
endpoint just tells you the key is missing instead of silently failing, so you can
verify the pipeline before wiring up billing.

### 2. Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Open the printed localhost URL. Vite proxies `/api` and `/files` to `localhost:8000`
(see `vite.config.js`), so both must be running.

### 3. Try it

1. Documents tab → upload a PDF (any real one — a manual, a report, a scanned form with
   a text layer).
2. Knowledge graph tab → click any node to jump to the Copilot with a related question
   pre-filled.
3. Copilot tab → switch persona (General / Maintenance & RCA / Compliance) and ask a
   question. The answer cites the exact source document and page it drew from.

## API reference

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | liveness + corpus size |
| POST | `/api/documents` | upload a PDF (`file`, optional `title`) |
| GET | `/api/documents` | list ingested documents |
| DELETE | `/api/documents/{doc_id}` | remove a document and its graph entries |
| GET | `/api/graph` | current knowledge graph as nodes/edges |
| POST | `/api/ask` | `{question, persona}` → grounded answer + citations |

## Project layout

```
backend/
  app/
    main.py            FastAPI app + routes
    pdf_ingest.py       parse + chunk PDFs
    vectorstore.py      TF-IDF retrieval (swap for Qdrant here)
    knowledge_graph.py  entity extraction + graph (swap for Neo4j here)
    rag.py              retrieval → prompt → Anthropic call → citation resolution
  storage/pdfs/         uploaded files (served at /files for citation links)
frontend/
  src/
    App.jsx             tabs, shared state
    api.js               fetch wrappers for the backend
    components/
      CopilotPanel.jsx   chat + persona switcher
      GraphPanel.jsx     SVG knowledge graph, clickable nodes
      DocumentsPanel.jsx upload + list + delete
```

## Known limits (be upfront about these when demoing)

- Scanned/image-only PDFs with no text layer return an ingestion error — no OCR pass wired up.
- TF-IDF retrieval is keyword-driven, not semantic; it will miss paraphrased questions
  that share no vocabulary with the source text. This is the single highest-value swap
  for a real deployment.
- The graph has no UI for editing/correcting a bad extraction — one bad regex match
  becomes a permanent node until the source document is deleted.
- Everything is in-memory; restarting the backend clears all ingested documents.
