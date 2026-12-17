# Knowlith

**AI-Powered Research Intelligence & Knowledge Synthesis Platform**

> *"Understand Research. Connect Ideas. Discover Knowledge."*

---

## Overview

Knowlith is a modular research intelligence platform designed to help users ingest, search, synthesize, and evaluate academic literature. The codebase is organized with a decoupled React frontend and FastAPI backend so future AI and RAG capabilities can be developed independently.

### Planned Capabilities
- Multi-paper academic PDF upload and management
- Structured PDF text and metadata extraction
- Semantic search using dense vector embeddings
- Retrieval-Augmented Generation (RAG) with source citations and page references
- Cross-paper comparison and literature review generation
- Evidence-backed research gap identification
- RAG quality evaluation and downloadable PDF reports

---

## Technology Stack

### Implemented Stack (Phases 1–5)
- **Frontend:** React, Vite, JavaScript, Tailwind CSS
- **Backend:** Python, FastAPI, Uvicorn, python-dotenv, python-multipart
- **PDF Processing:** PyMuPDF (`pymupdf`)
- **Chunking:** Modular token-aware, page- & section-preserving chunker
- **Embeddings:** Sentence Transformers (`BAAI/bge-small-en-v1.5`, 384 dims, CPU local inference)
- **Vector Database:** Qdrant (`qdrant-client`, persistent local mode by default + Qdrant Cloud support)
- **Testing:** pytest, httpx

### Planned Integrations (Later Phases)
- **LLM & Orchestration:** Google Gemini API, LangChain
- **Evaluation & Reporting:** Ragas, ReportLab
- **Database & Version Control:** PostgreSQL, Git / GitHub

---

## Project Structure

```text
Knowlith/
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── .gitignore
│   ├── requirements.txt
│   └── app/
│       ├── main.py
│       ├── api/
│       │   └── routes/
│       │       └── health.py
│       ├── core/
│       │   └── config.py
│       ├── models/
│       └── services/
│           ├── pdf_processor/
│           ├── embeddings/
│           ├── retrieval/
│           ├── llm/
│           ├── evaluation/
│           └── reports/
└── frontend/
    ├── .env.example
    ├── .gitignore
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── index.css
        ├── pages/
        │   └── LandingPage.jsx
        └── services/
            └── api.js
```

---

## Setup Instructions (Windows 11 / PowerShell)

### 1. Backend Setup

```powershell
cd backend

# Create virtual environment (if not already created)
python -m venv venv

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Optional: configure environment variables
Copy-Item .env.example .env
```

Start the FastAPI development server:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The backend will be available at:
- Health endpoint: `http://127.0.0.1:8000/health`
- Versioned health endpoint: `http://127.0.0.1:8000/api/v1/health`
- Interactive API docs: `http://127.0.0.1:8000/docs`

### 2. Frontend Setup

Open a second PowerShell terminal in the project root:

```powershell
cd frontend

# Install dependencies
npm install

# Optional: configure environment variables
Copy-Item .env.example .env
```

Start the Vite development server:

```powershell
npm run dev
```

The frontend will be available at `http://localhost:5173`.

---

### 3. Running Backend Tests

```powershell
cd backend
.\venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -v
```

---

## API Endpoints

- `GET /health` and `GET /api/v1/health` — service health check
- `POST /api/v1/documents/upload` — upload a PDF (`multipart/form-data`), validate file size/signature/encryption, and extract document metadata + page-numbered text (temporarily cached in memory for follow-up chunking)
- `POST /api/v1/documents/{document_id}/chunk` — split an extracted temporary document into token-aware, page- and section-preserving text chunks (default `800` tokens, `120` overlap)
- `POST /api/v1/documents/{document_id}/embed` — generate L2-normalized `384`-dimensional vector embeddings for an already chunked document using `BAAI/bge-small-en-v1.5`
- `POST /api/v1/documents/{document_id}/index` — batch-upsert a document's generated embeddings and full provenance metadata into Qdrant using deterministic UUIDv5 point IDs
- `POST /api/v1/search` — semantic cosine similarity search across Qdrant passages (supports `query`, `top_k`, and optional `document_id` filter)
- `DELETE /api/v1/documents/{document_id}/vectors` — delete all Qdrant vector points belonging to a specific `document_id` without affecting other documents
- `GET /api/v1/vector-store/status` — inspect Qdrant connection status, mode, collection configuration, and total stored points

---

## Qdrant Vector Database Integration

### What Qdrant Is & Why Knowlith Uses It
Qdrant is a vector similarity search engine designed to store dense embeddings alongside structured JSON payloads. Knowlith uses Qdrant to persist 384-dimensional chunk vectors and their exact source metadata (`document_id`, `filename`, `section`, `start_page`, `end_page`, `source_pages`) so researchers can run semantic queries across papers without re-embedding documents on every session.

### Local Persistent Storage Setup (Default — No Docker Required)
Knowlith uses `qdrant-client` in embedded local persistent mode by default:
```dotenv
QDRANT_MODE=local
QDRANT_LOCAL_PATH=./data/qdrant
QDRANT_COLLECTION_NAME=knowlith_research
QDRANT_UPSERT_BATCH_SIZE=64
```
- Local database files are stored under `backend/data/qdrant` (excluded from Git via `.gitignore`).
- A single reusable `QdrantClient` instance is shared across requests and closed cleanly on shutdown.
- Indexed collections and vectors persist across backend restarts.

### Qdrant Cloud Configuration
To switch to Qdrant Cloud later without code changes, set in `backend/.env` (never commit secrets):
```dotenv
QDRANT_MODE=cloud
QDRANT_URL=https://<your-cluster-id>.qdrant.io
QDRANT_API_KEY=<your-qdrant-api-key>
QDRANT_COLLECTION_NAME=knowlith_research
```
Cloud mode validates `QDRANT_URL` and `QDRANT_API_KEY` strictly and never silently falls back to local mode.

### Collection Configuration
- **Collection Name:** `knowlith_research`
- **Vector Size:** `384` (matches `BAAI/bge-small-en-v1.5`)
- **Distance Metric:** `COSINE`
- **Point IDs:** Deterministic UUIDv5 derived from `document_id` + `chunk_id` so re-indexing updates existing points rather than creating duplicates.

### Running Vector Store & Persistence Tests
```powershell
cd backend
.\venv\Scripts\Activate.ps1

# Run full suite (unit tests + real local persistent Qdrant restart test)
pytest -v

# Run only real local Qdrant persistence test
pytest -v -m real_qdrant
```

---

## Advanced Hybrid Retrieval Engine (Phase 6)

### What Hybrid Retrieval Means & Why Knowlith Combines Dense + BM25
- **Dense Vector Retrieval (`BAAI/bge-small-en-v1.5` + Qdrant):** Captures conceptual meaning and semantic paraphrases across 384-dimensional cosine similarity space.
- **BM25 Lexical Retrieval (SQLite FTS5):** Matches exact technical terms, model identifiers, acronyms, chemical/algorithmic notation, and rare proper nouns using SQLite FTS5 (`porter unicode61` tokenizer) and BM25 ranking.
- **Why Combine Both:** Dense retrieval excels at semantic similarity ("how context survives page breaks") while BM25 excels at exact terminology (`RRF_K=60`, `fitz.open`, `XQ-742`). Combining both reduces blind spots across academic queries.

### Reciprocal Rank Fusion (RRF)
Knowlith merges independent dense and BM25 rankings using Reciprocal Rank Fusion:
```text
RRF_score(d) = Σ 1 / (k + rank_i(d))
```
where `k` (`RRF_K`, default `60`) dampens extreme top-rank dominance without requiring score normalization across heterogeneous cosine and BM25 scales.

### Optional Cross-Encoder Reranking
- **Model:** `cross-encoder/ms-marco-MiniLM-L-6-v2` via `sentence-transformers` `CrossEncoder`
- **Behavior:** Disabled by default (`RERANKER_ENABLED=false`) and loaded lazily only on explicit reranking requests (`enable_reranking=true`).
- **Scope:** Reranks only the top hybrid candidates (`RERANKER_TOP_K`, default `10`) on CPU (`RERANKER_DEVICE=cpu`), preserving exact `RRF` fallback availability if the user disables reranking.

### SQLite FTS5 Configuration & Index Synchronization
```dotenv
SQLITE_FTS_PATH=./data/knowlith_lexical.db
RRF_K=60
RETRIEVAL_CANDIDATE_K=20
MAX_CONTEXT_TOKENS=3000
RERANKER_ENABLED=false
RERANKER_MODEL_NAME=cross-encoder/ms-marco-MiniLM-L-6-v2
RERANKER_TOP_K=10
RERANKER_DEVICE=cpu
```
- **Synchronized Indexing & Deletion:** `POST /api/v1/documents/{document_id}/index` and `DELETE /api/v1/documents/{document_id}/vectors` update both Qdrant and SQLite FTS5 via `DualIndexSynchronizer` and surface `IndexSyncError` if either store fails rather than reporting silent success.
- **Recovery / Reconciliation:** `POST /api/v1/retrieval/reconcile` scans Qdrant payloads and repairs missing or orphan SQLite FTS5 rows automatically.
- **Metadata Filtering:** Consistent filtering by `document_id`, `filename`, `section`, and overlapping `start_page`–`end_page` ranges across both dense and BM25 stores.

### Retrieval API Endpoints
- `POST /api/v1/retrieval/search` — Hybrid (`dense` + `bm25` + `RRF`) or semantic-only search with optional cross-encoder reranking, metadata filters, context token budget enforcement, per-stage diagnostics, and exact page provenance.
- `GET /api/v1/retrieval/status` — Reports dense Qdrant readiness, BM25 lexical chunk count, index sync status, RRF constant, and reranker load state.
- `POST /api/v1/retrieval/reconcile` — Rebuilds/repairs the SQLite FTS5 lexical index using Qdrant as the source of truth.
- `POST /api/v1/search` — Preserved Phase 5 dense semantic search endpoint.

### Retrieval Evaluation Metrics
Knowlith includes a reproducible benchmark harness (`app/services/retrieval/evaluation.py` and `backend/tests/test_retrieval_evaluation.py`) computing:
- **Precision@K** — Fraction of top-K retrieved passages matching ground-truth chunk IDs.
- **Recall@K** — Fraction of ground-truth relevant chunks retrieved in top-K.
- **MRR (Mean Reciprocal Rank)** — Average `1 / rank` of the first relevant passage.
- **nDCG@K** — Position-discounted binary relevance ranking quality.

### CPU & Memory Considerations (Windows 11, 16 GB RAM, No GPU)
- Keep Uvicorn single-process in local development (`uvicorn app.main:app --port 8000` without `--reload`) and cap BLAS/PyTorch threads (`OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`) with `low_cpu_mem_usage=True`.
- `BM25LexicalStore` runs inside Python's built-in SQLite FTS5 WAL engine with negligible RAM overhead.
- `CrossEncoderReranker` loads lazily and processes at most `RERANKER_TOP_K` candidates per query to keep CPU latency and memory predictable.

---

## Embedding Generation Engine

### What Embeddings Are & Why Knowlith Uses Them
Embeddings convert text chunks into dense lists of numbers (vectors) that capture semantic meaning. Instead of matching only exact keywords, Knowlith will use these vectors in upcoming semantic search and RAG phases to find research passages with related concepts even when authors use different phrasing.

### Model & Vector Specifications
- **Model:** `BAAI/bge-small-en-v1.5` via `sentence-transformers`
- **Vector Dimension:** `384`
- **Normalization:** L2-normalized (`normalize_embeddings=True`), so vector magnitudes equal `1.0` and cosine similarity reduces to a fast dot product
- **Inference Mode:** Local CPU inference by default (`EMBEDDING_DEVICE=cpu`, `EMBEDDING_BATCH_SIZE=32`); no external paid API or dedicated GPU required

### Initialization, Caching & Hardware Considerations
- **Download & First-Time Initialization:** The model weights (~130 MB) are downloaded automatically from Hugging Face Hub on first use and cached locally in the user's Hugging Face cache directory (`~/.cache/huggingface`). Subsequent runs load from local disk.
- **Single-Instance Reuse:** `EmbeddingModelManager` uses thread-safe lazy initialization to load `BAAI/bge-small-en-v1.5` once and reuse it across all requests.
- **Windows 11 / 16 GB RAM Considerations:** Inference runs in FastAPI's threadpool (`run_in_threadpool`) with serialized batch encoding (`batch_size=32`) so the API event loop stays responsive and concurrent requests do not spike RAM usage.

### Running the Embedding Endpoint
1. Upload a PDF via `POST /api/v1/documents/upload` and note `document_id`.
2. Generate chunks via `POST /api/v1/documents/{document_id}/chunk`.
3. Generate embeddings via `POST /api/v1/documents/{document_id}/embed` (or click **Generate Embeddings** in the **Documents → Text Chunks** UI tab).

To run the optional real-model integration test (`test_real_bge_small_model_integration`):
```powershell
$env:KNOWLITH_RUN_REAL_MODEL_TESTS="1"
pytest -v -m real_model
```

---

## Verifying the Connection

1. Ensure the FastAPI backend is running on port `8000`.
2. Ensure the Vite frontend is running on port `5173`.
3. Open `http://localhost:5173` in your browser.
4. Confirm that the **Backend API Connection** card displays status `ok`, service `Knowlith`, and environment `development`.

---

## Environment Variables

Never commit `.env` files or API secrets to version control. Use `backend/.env.example` and `frontend/.env.example` as templates for local configuration.
