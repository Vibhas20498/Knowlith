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

### Current Foundation & Phase 2
- **Frontend:** React, Vite, JavaScript, Tailwind CSS
- **Backend:** Python, FastAPI, Uvicorn, python-dotenv, python-multipart
- **PDF Processing:** PyMuPDF (`pymupdf`)
- **Testing:** pytest, httpx

### Planned Integrations (Later Phases)
- **PDF Processing:** PyMuPDF
- **Embeddings & Vector Store:** Hugging Face Sentence Transformers, Qdrant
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
- `POST /api/v1/documents/upload` — upload a PDF (`multipart/form-data`), validate file size/signature/encryption, and extract document metadata + page-numbered text

---

## Verifying the Connection

1. Ensure the FastAPI backend is running on port `8000`.
2. Ensure the Vite frontend is running on port `5173`.
3. Open `http://localhost:5173` in your browser.
4. Confirm that the **Backend API Connection** card displays status `ok`, service `Knowlith`, and environment `development`.

---

## Environment Variables

Never commit `.env` files or API secrets to version control. Use `backend/.env.example` and `frontend/.env.example` as templates for local configuration.
