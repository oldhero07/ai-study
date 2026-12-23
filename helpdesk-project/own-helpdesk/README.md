# Employee Helpdesk Agent

Independent GoAified internship assignment implementation: secure, citation-backed HR/IT support.

**Status:** Phase 1 scaffold only. API liveness and Streamlit connectivity code are present; chat and voice are not implemented. No live tests have been run yet.

See [system design](docs/system-design.md) for the architecture, permission boundaries, synthetic data and planned evaluation.

## Setup

Recommended Python 3.12, uv, and Docker with Compose.
```sh
cp .env.example .env
uv python install 3.12
uv sync --extra dev
docker compose up --build
```
Open http://localhost:8501. API health: http://localhost:8000/health. API docs: http://localhost:8000/docs.

For the scaffold alone, after uv sync, start separate terminals:
```sh
uv run uvicorn helpdesk.api:app --reload
uv run streamlit run frontend/app.py
```
Run initial liveness check with `uv run pytest`.

The .env.example contains placeholders, not keys. Provider integration is pending; scaffold runs without a key. Database bootstrap credentials are for local development only; scoped runtime roles must be added before exposing employee tools. If changing the password, also update DATABASE_URL for local (non-Docker) development.

## Completion

- [x] Design and synthetic data
- [x] Project and Compose scaffold
- [ ] Dependency installation and clean boot
- [ ] Vector ingestion and retrieval
- [ ] Real MCP and scoped DB access
- [ ] LangGraph orchestration
- [ ] Guardrails and evaluation
- [ ] Voice parity
- [ ] Confirmed mock ticket creation
- [ ] Actual README test answers and Loom
