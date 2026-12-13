# TaxVelocity — an AI platform for tax advisors

A monorepo for an internal AI workspace used by tax and advisory teams: a grounded research chat, a reviewer agent, a tax memo generator, a slide/deck generator, a knowledge hub and a prompt library — all behind one dashboard.

## What it does

| Module | What it does |
| --- | --- |
| **Company Brain** | Chat over tax regulation and internal knowledge. Questions are routed to domain handlers (Tax, Trade, ESG, PMO), turned into a retrieval plan, answered from retrieved passages, and returned with sources. |
| **Reviewer Agent** | Reviews a draft against guidance and returns structured findings instead of free-form text. |
| **Tax Memo Generator** | Turns facts and questions into a structured memo (typed Pydantic schema: issues, statutes, case law, treaties, alternative interpretations, conclusion) and exports to Word. |
| **Slide Generator** | Plans a deck with an LLM, then renders editable PowerPoint through several renderers (native python-pptx, PptxGenJS, HTML→PPTX hybrid) against a branded template. |
| **Knowledge Hub** | Upload and index documents for retrieval. |
| **Transfer Pricing / Local File Updater** | Year-over-year update of transfer-pricing documentation (see the separate `tp-local-file-updater` repo). |
| **Prompt Library / Generator** | Curated and generated prompts for advisors. |

## Architecture

```
Next.js 16 dashboard (React 19, Tailwind, Clerk auth)
        │  REST
        ▼
FastAPI backend ──► domain router (tax / trade / esg / pmo / general)
        │                 │
        │                 ├─► retrieval plan ─► Azure AI Search (hybrid) ─► MMR diversification ─► reranker
        │                 └─► answer synthesis (Azure OpenAI) with source attribution
        ├─► generators: tax memo (docx), slides (pptx), reviewer
        └─► Cosmos DB (chat history, artifacts, signals)
```

Key design choices:
- **Structured outputs everywhere.** Memo, review and slide plans are typed schemas, so the UI and exporters never parse free text.
- **Retrieval quality is measured.** `backend/app/services/rag_eval.py` plus eval fixtures in `backend/tests/fixtures/` score retrieval and answers so changes can be compared.
- **Template is the source of truth for decks.** HTML is used for preview only; final slides are generated against the `.pptx` master so they stay editable.

## Tech stack

- **Backend:** Python, FastAPI, Pydantic, Azure OpenAI, Azure AI Search, Cosmos DB, python-docx, python-pptx
- **Frontend:** Next.js 16 (App Router), React 19, Tailwind CSS, Clerk
- **Testing:** pytest, Playwright

## Repository layout

```
backend/app/
  api/, router/        FastAPI routes
  domains/             domain handlers (tax, trade, esg, pmo, general)
  services/            RAG core, reranker, MMR, generators, converters
  tax_velocity/        tax-specific services and prompts
  schemas/             typed request/response models
frontend/app/dashboard/modules/   one folder per product module
```

## Run locally

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# create backend/.env (see below)
uvicorn app.main:app --reload --port 8000

# frontend
cd frontend
npm install
npm run dev
```

Minimum backend environment:

```env
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_API_VERSION=2024-12-01-preview
BASE_MODEL=gpt-5.2
AZURE_OPENAI_EMBED_DEPLOYMENT=text-embedding-3-large
# optional
AZ_SEARCH_ENDPOINT=...
AZ_SEARCH_API_KEY=...
AZURE_COSMOS_ENDPOINT=...
AZURE_COSMOS_KEY=...
```

API docs: `http://localhost:8000/docs` · App: `http://localhost:3000`

## How I built it

I worked as both requirements engineer and developer: sitting with advisors to capture the workflow, writing a short spec per module, then building with several AI coding agents in parallel (backend, frontend, tests) while I reviewed and made the product decisions. The platform grew module by module over about a year, each one shipped to real users before the next started.
