# Employee Helpdesk Agent

Independent GoAified internship assignment implementation: secure, citation-backed HR/IT support.

**Status:** Local text-agent demo implemented; RAG and MCP verified, text API and UI ready for live smoke testing. Voice and expanded security tests are pending.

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

## MCP development checkpoint

After starting the database, initialize the scoped employee lookup function:
```sh
uv run python -m helpdesk.mcp_tools.setup_db
uv run python -m helpdesk.mcp_tools.client --caller E202 --employee E202
uv run python -m helpdesk.mcp_tools.client --caller E202 --employee E203
RUN_MCP_INTEGRATION=1 uv run pytest
```

The first query returns 12 annual leave days; the second returns not_available. The CLI caller parameter simulates a synthetic session. The actual MCP tool schema contains no caller argument. The private subprocess receives its principal from the trusted host. The database role has no direct table SELECT permission and executes only the lookup function. This is not real authentication; machine operators with runtime database credentials remain trusted. Keep runtime credentials server-side.

For a clean Compose boot, after the API container is ready run `docker compose exec api python -m helpdesk.mcp_tools.setup_db`. The setup command also provisions a separate policy-reader role. The development MCP password defaults to a placeholder. If overriding it, align MCP_DATABASE_URL (host) and MCP_DB_PASSWORD (Compose); similarly align RAG_DATABASE_URL and RAG_DB_PASSWORD for the policy role. Never commit real credentials.

## Text-agent test

Start the API and Streamlit in separate terminals after the database and MCP setup:

```sh
uv run uvicorn helpdesk.api:app --port 8000
uv run streamlit run frontend/app.py
```

Open http://localhost:8501. Synthetic demo accounts use codes of the form E202-demo (e.g. E201-demo for the Product manager). This is a publicly documented simulation only — not production authentication. The server issues a temporary opaque session token and derives the caller from it, never from chat input. Sessions expire or end on logout/restart. Keep this demo local and use only fictional data.

The policy-reader role can only read policy_chunks, not employee records or write policies. Input and output use pattern-based PII masking; suspicious policy passages are excluded before model evidence selection. These are limited safeguards, not proof of immunity to all injections or PII disclosure.
