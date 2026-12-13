# Backend Developer Guide

This FastAPI service powers the platform APIs that the dashboard calls. Use this document whenever you need to understand the layout or add new backend features.

## Folder Layout
- `app/`
  - `main.py` – FastAPI app factory that wires CORS and registers routers.
  - `__init__.py` – loads environment variables early so `settings` is ready everywhere.
  - `api/`
    - `router.py` – central include point for all versioned routers.
    - `v1/` – per-feature routers (`audit.py`, `chat.py`, `pipeline.py`, etc.) exposing public endpoints.
  - `core/` – shared infrastructure: environment loading (`env.py`), configuration (`config.py`), CORS, LLM client, gatekeeper, and prompt-context helpers.
  - `domains/` – business logic split by advisory domain (tax, trade, ESG, PMO, general) plus `_common.py` utilities and persona prompts in `prompts/`.
  - `router/` – classifier helpers that decide which domain handles an incoming chat.
  - `schemas/` – Pydantic request/response models shared by routers.
  - `services/` – long-running or IO-heavy workflows (pipeline runner, proposal automator, VAT checker, audit assistant, search agent).
  - `utils/` – lightweight helpers such as temporary upload persistence.
- `index.py` – minimal health endpoint used by some deployment targets.
- `pyproject.toml` / `requirements.txt` – dependency manifests for packaging or ad-hoc installs.
- `.vercelignore`, `.env.example` (if present) – deployment and environment aids.

## Working Locally
1. Create and activate a Python 3.12+ virtualenv.
2. Install dependencies: `pip install -r requirements.txt` (or `pip install -e .` from `backend/` if you prefer the `pyproject` lock).
3. Provide environment variables (`backend/.env`). The project expects Azure OpenAI, Azure Search, and origin settings.
4. Run `uvicorn app.main:app --reload --port 8000` from the `backend/` folder.

### Search & Research Integrations
Recent updates added a hybrid search agent (Azure Cognitive Search + local embeddings) and external research helpers. Make sure these services are configured before exercising `/api/chat` or `/api/pipeline`:

- **Azure AI Search** – configure `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_KEY`, `AZURE_SEARCH_INDEX_NAME`. The current pipeline uses **hybrid mode only** (semantic ranker is disabled), so usage stays within the free lexical/vector quotas.
- **Firecrawl** (`firecrawl-py`) – used for deep research. Set `FIRECRAWL_API_KEY` if you enable the “Deep Research” toggle in the UI.
- **DuckDuckGo Search** (`duckduckgo-search`) and **Google SERP API** (`google-search-results`) – optional fallbacks for rapid news snippets; set `SERPAPI_KEY` if you plan to hit the Google endpoint.
- **LiteLLM** (`litellm`) – centralizes access to multiple LLM providers; see `app/core/config.py` for provider-specific env keys.

All of these libraries are pinned in `requirements.txt`. After editing the config, rerun `pip install -r requirements.txt` so your virtualenv picks up any new pins.

## Running Tests
Tests are located in `backend/tests/` and excluded from deployment.

1. Install test dependencies: `pip install -r requirements-dev.txt`
2. Run all tests: `pytest`
3. Run with coverage: `pytest --cov=app --cov-report=html`
4. Run specific test file: `pytest tests/test_ppt_generation.py`
5. Run tests matching pattern: `pytest -k "test_html"`

Test suites:
- `test_ppt_generation.py` – End-to-end PPT generation with various slide types
- `test_api.py` – API endpoint tests (health checks, PPT endpoints)
- `test_transformations.py` – HTML enrichment and transformation pipeline

The `tests/` directory is excluded from Vercel deploys via `.vercelignore`.

## Common Contribution Tasks

### Add a New API Endpoint
1. Create a new router module in `app/api/v1/`. Follow the existing pattern: build an `APIRouter`, define request/response models from `app.schemas`, and call into service functions.
2. Register the router inside `app/api/router.py` with an appropriate `prefix` and `tags`. This automatically exposes it on `/api/<prefix>`.
3. If the endpoint needs new business logic, place it in `app/services/` (for workflows) or `app/domains/` (for domain-specific reasoning). Keep routers thin.
4. Add any new Pydantic models to `app/schemas/` and reuse shared fields via `app/schemas/common.py` where possible.
5. Update or add unit/integration tests (if you introduce a testing suite) and document the endpoint in whichever API reference you maintain.

### Extend the Chat Pipeline or Domains
- For a new advisory domain, add a module under `app/domains/` and a matching prompt template in `app/prompts/`. Register the domain in `app/services/pipeline.py.HANDLERS` and, if it should be routable, extend the classifier labels in `app/router/helpers.py`.
- To tweak prompt assembly or safety checks, modify the utilities in `app/core/context_builder.py` or `app/core/gatekeeper.py`.

### Integrate a New External Service
- Place long-running integrations under `app/services/`, keeping them pure functions that accept simple data structures.
- Expose configuration keys via `app/core/config.py` so they can be set through environment variables.
- Reuse `app.utils.uploads` for temporary files instead of rolling your own.

### Update Dependencies Safely
- Pin versions in `requirements.txt` (or `pyproject.toml`) and check the impact on transitive packages.
- If a library needs environment setup (e.g., Azure credentials), document it in this README after you validate the flow.

## Code Style and Conventions
- FastAPI routers stay slim; real work happens in `services/` or `domains/`.
- Keep Pydantic models in `schemas/` so both routers and services can share them.
- Use async endpoints only when IO-bound; most services are synchronous and run fine under FastAPI’s threadpool executor.
- When adding prompts or template files, include a short module docstring to explain the expected placeholders.

By following these conventions you can confidently add features—whether that’s a new `/api/v1/...` route, a specialized domain handler, or another integration—without disturbing the existing structure.
