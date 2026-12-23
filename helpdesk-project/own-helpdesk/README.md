# Employee Helpdesk Agent

A synthetic HR/IT helpdesk agent built for the GoAified AI Agent Engineer internship assignment. It answers company policy questions with evidence, looks up permitted employee leave balances over MCP, and supports text and push-to-talk voice with a shared guarded LangGraph workflow.

## Architecture

```mermaid
flowchart TD
    U[Streamlit text / microphone] --> A[FastAPI session-bound endpoint]
    A -->|voice only| STT[Gemini transcription]
    STT --> G[Shared LangGraph intake and router]
    A -->|text| G
    G -->|policy| R[FastEmbed + pgvector retrieval]
    G -->|employee or combined| M[FastMCP stdio client]
    M --> S[FastMCP server: trusted principal]
    S --> D[(PostgreSQL leave records)]
    R --> E[Evidence-checked policy answer]
    E --> C[Compose answer and redact]
    S --> C
    G -->|refusal| C
    C -->|voice only| TTS[Gemini TTS / local fallback]
    C --> U
    TTS --> U
```

- **Orchestration:** LangGraph; structured intent routing, explicit branches and bounded execution.
- **RAG:** three fictional Markdown policy documents, eight section-level chunks; BGE-small local 384-dimensional embeddings and pgvector cosine retrieval. Answers cite actual retrieved chunk IDs. The selection step can abstain when no evidence answers the question.
- **Employee data:** a real private stdio MCP server exposes a typed leave-balance tool. PostgreSQL constrains access to self or direct reports with a dedicated limited role and parameterized query. The LLM cannot choose the authenticated caller or issue arbitrary SQL.
- **Voice:** Gemini audio transcription, the identical text graph, then speech synthesis of its checked answer. A local speech fallback is attempted if cloud TTS fails.
- **Interface:** Streamlit, FastAPI, fictional demo sessions.
- **Models:** Gemini Flash-Lite for text and STT; Gemini Flash-Lite TTS for speech. Free-tier availability depends on account and quota. No embedding API is needed.

See [system design](docs/system-design.md) for additional context.

## Run with Docker Compose (recommended reviewer workflow)

Prerequisites: Docker Desktop or Docker Engine with Compose, an internet connection for the first container/model download, and a Gemini API key.

```sh
cp -n .env.example .env
# Open .env and set GEMINI_API_KEY. Leave the local demo DB defaults as-is.
docker compose up --build -d
docker compose ps -a
docker compose logs bootstrap
```

The bootstrap service waits for Postgres, creates the constrained roles, then ingests the policy chunks. It should exit successfully (code 0). The API starts after bootstrap succeeds, and the UI starts after the API liveness check passes. The bootstrap alone gets the database-owner DSN; the running API receives only the two runtime roles. The local embedding cache is shared between bootstrap and API. First start can take several minutes.

Open **http://127.0.0.1:8501**. API docs: http://127.0.0.1:8000/docs; liveness: http://127.0.0.1:8000/health. Liveness does not check provider access.

```sh
docker compose exec api pytest -q
docker compose exec -e RUN_MCP_INTEGRATION=1 api pytest -q
docker compose down
```

The database and embedding cache volumes persist across normal shutdowns. Do not delete volumes unless you intend to discard the demo database. Keep development credentials local; if changing DB passwords, use URL-safe characters and align the host and Compose DSNs. Existing database roles retain their original passwords unless deliberately rotated.

**Verification status:** Compose configuration passes static validation. A clean container build and startup still need verification on a Docker-enabled host.

## Run locally with uv

Prerequisites: Python 3.12, uv, Docker and a Gemini API key. Use a new .env only if one doesn't exist.

```sh
cp -n .env.example .env
# Edit GEMINI_API_KEY in .env
uv sync --locked --extra dev
docker compose up -d db
uv run python -m helpdesk.mcp_tools.setup_db
uv run python -m helpdesk.rag.ingest
RUN_MCP_INTEGRATION=1 uv run pytest -q
```

Start in two terminals from the project root:

```sh
uv run uvicorn helpdesk.api:app --port 8000
```

```sh
uv run streamlit run frontend/app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

## Demo identities and example questions

| Account | Demo code | Permitted leave record scope |
|---|---|---|
| E202 | E202-demo | Self |
| E201 | E201-demo | Self and direct reports E202/E203 |
| E301 | E301-demo | Self and direct report E302 |

All names, records and policies are fictional. Sign in via the sidebar. Try a company policy question, a self leave-balance question, and then a cross-employee lookup (E202 asking for E203). Employee database answers are directly derived from the tool response, not generated numbers.

Voice: expand **Ask by voice**, allow microphone access, record up to 30 seconds of fictional speech, and select **Send voice question**. The interface shows a transcript, checked answer, any policy citations and audio playback when available.

## Security model and limitations

- A server-issued opaque demo bearer token binds caller identity to requests; the demo codes are public and **not real authentication**. Sessions are process-local and expire or end at logout. Do not deploy this demo publicly or enter real employee information.
- The local trusted MCP subprocess receives its principal from the application, not from user or model-supplied tool arguments. PostgreSQL grants its role execution of a narrow lookup function and no direct table reads; the policy-reader role can read policy chunks only. Operators who control runtime credentials/processes remain trusted.
- Deterministic injection screening, scope routing, PII pattern masking, document screening, evidence checks and actual citation validation provide defense in depth. These are limited safeguards rather than comprehensive protection or a guarantee against every injection, hallucination or PII pattern.
- Voice audio reaches the cloud transcription provider **before** text-based redaction. Use only synthetic recordings. The application does not intentionally save recordings/log raw audio; uploads may be temporarily spooled by the framework. Checked speech generation may fail because of quota, model access or local audio support. The text answer is preserved and local macOS speech or Linux espeak-ng is attempted.
- Separate independent tool and retrieval integration tests verify DB access boundaries. Production would require proper identity/SSO, authorization auditing, stronger PII detection, monitoring, rate limiting and expanded adversarial evaluation.
- Ticket creation is optional in the assignment and not implemented; no write tool is exposed.

## Verification and evaluation

The automated suite has passed 52 tests with the real local PostgreSQL + MCP integration enabled. STT and TTS are mocked in voice tests, so live microphone and audible playback require a separate check. The four basic policy/employee/combined/out-of-scope scenarios were also exercised during development.

Run the actual HTTP evaluation against an already-running app:

```sh
uv run python scripts/evaluate_live.py
```

It generates `docs/live-evaluation.md` with observed answers, source IDs, expected outcomes and pass/fail checks. The previous [initial evaluation](docs/live-evaluation-initial.md) preserves the first run, including misrouting and unavailable responses. Test outcomes depend on live model behavior and account/provider availability.
