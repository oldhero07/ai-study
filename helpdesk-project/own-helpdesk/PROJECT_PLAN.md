# GoAified HR/IT Helpdesk Agent — Build & Learn Plan

**Owner:** Himesh • **Deadline:** 27 December 2026 (time unspecified) • **Target submission:** 26 December  
**Last updated:** 24 December 2026 • **Current phase:** Phase 7 — live HTTP evaluation and Compose packaging; clean container boot and live voice playback verified; video length correction pending

This is the working checklist for our independent implementation. Follow it in order, revisit only the linked sections when blocked, and do not move to the next phase until its checkpoint is demonstrated. Check off tasks only after actually verifying them. All employee records and policies are fictional.

## 1. What must be delivered

- [ ] HR and IT policy documents in a vector database; policy answers with sources.
- [ ] Real MCP server/client connecting to PostgreSQL for employee-specific questions.
- [ ] Prompt-injection mitigation, PII redaction in outputs, and refusal outside HR/IT.
- [ ] At least 10 executed test questions and actual answers in README, including at least two injection attempts and one unanswerable question.
- [ ] Spoken question and spoken answer, using the same guardrails as text.
- [x] Docker Compose and .env.example (strongly preferred); clean build verified.
- [ ] Optional mock create_ticket tool, with confirmation and idempotency.
- [ ] Independently authored GitHub repository, documented limitations, and Loom under 5 minutes containing one voice exchange.
- [ ] Email alok@goaified.com with repo link, Loom link, a few lines on the hardest part and what you would improve.

The deadline is from the assignment email. Submit early because the closing time is not specified. Do not copy the reference submission or reuse its reported results; make every test and design decision your own.

## 2. Locked stack and deliberate choices

| Component | Choice | Reason |
|---|---|---|
| Language | Python 3.12 | Reproducible dependency environment |
| Orchestration | LangGraph | Explicit graph, bounded tool use and conditional routing |
| API | FastAPI | Shared text and voice backend |
| UI | Streamlit | Quick UI, recording and playback; avoid separate JS build |
| Data | PostgreSQL + pgvector | Structured records and vector search in one DB |
| Embedding | FastEmbed + BAAI/bge-small-en-v1.5 (384 dimensions) | Local inference, no embedding API quota |
| MCP | FastMCP, candidate stdio transport | Real typed tool protocol; simpler local integration |
| LLM/voice | Gemini text; voice candidates pending; free-tier APIs only | Verify actual model access and quota first |
| Tests | pytest, deterministic fakes + real integration tests | Repeatable assertions and actual results |
| Packaging | Docker Compose | Reproducible database, API and UI |

Text LLM: Gemini 3.5 Flash-Lite (default, pending free-tier verification). Groq Whisper Large V3 Turbo and Orpheus English remain provisional voice candidates. They are provisional, not guaranteed to be available on your account. Do not enable paid billing. If the candidate LLM fails tool calling, choose another free model after testing. Keep provider adapters separate.

## 3. Architecture and contracts

```mermaid
flowchart TD
 U[Streamlit: text or mic] --> A[FastAPI session and request validation]
 U -. audio .-> STT[STT]
 STT --> A
 A --> I[Input privacy, scope and injection checks]
 I --> G[LangGraph route]
 G --> R[Policy retrieval]
 G --> M[MCP client]
 R --> V[(Postgres + pgvector)]
 M --> S[FastMCP server: authorization]
 S --> P[(Employee and ticket tables)]
 R --> E[Evidence checks]
 S --> E
 E --> O[Output redaction and validation]
 O --> U
 O -. voice .-> TTS[TTS]
 TTS --> U
```

Graph nodes are proposed: intake / route / policy_search / employee_lookup / compose / validate / refuse; optionally confirmation and create_ticket. Combined routes may call both information tools. LangGraph controls state and transitions, the LLM handles bounded intent and wording, and trusted code handles access and validation.

Planned API endpoints: GET /health (present), POST /chat, POST /voice, and a demo session establishment endpoint. Use a single guarded processing function for text and transcribed speech. Voice synthesis consumes only the checked answer. Return a structured response with status, answer, actual source IDs, and non-sensitive tool/decision metadata. Never show internal prompts or tool credentials.

Planned MCP tools: get_leave_balance(employee_id, leave_type), optionally get_ticket_status and create_ticket. Principal information is supplied via trusted application context, not an LLM argument. Do not expose arbitrary SQL. Stable document and section IDs are attached to chunks; any claimed citation must resolve to an accepted retrieved chunk.

Detailed design and 13 proposed evaluation cases: [docs/system-design.md](docs/system-design.md).

## 4. Study workflow and resource map

Already covered: agent fundamentals, RAG, SQL basics. Revisit them only for the current task. MCP and security were not fully covered; learn through small isolated exercises before integration.

For every milestone:
1. Understand the intuition and draw the data flow.
2. Read only the relevant documentation or video chapter (typically 15–30 min).
3. Write or inspect a minimal isolated implementation.
4. Run a positive case and a negative case.
5. Record what was verified, errors encountered, and the next action.
6. Explain the component from memory before continuing.

Resources from our AI Engineering Roadmap:
- Week 1–2: [Python pytest video](https://www.youtube.com/watch?v=YbpKMIUjvK8), [GitHub Hello World](https://docs.github.com/en/get-started/start-your-journey/hello-world).
- Week 3: [SQLBolt](https://sqlbolt.com/) — SELECT, WHERE, JOIN, table relationships; skip introductory material you remember.
- Week 4: [Hugging Face LLM course](https://huggingface.co/learn/llm-course/chapter1/1) — only if token/context or embeddings need revision.
- Week 6: [Beginner Local RAG System](https://github.com/jamwithai/beginner-local-rag-system) — ingestion, vector search, metadata.
- Week 7: [FastAPI dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/) — sessions/authorization boundaries.
- Week 8: [Docker for Beginners](https://www.youtube.com/watch?v=3c-iBn73dDE) — images, containers, networks and persistent volumes.
- Week 9: [Production Agentic RAG course](https://github.com/jamwithai/production-agentic-rag-course) — only routing and tool integration sections.
- Week 11: [Hugging Face MCP key concepts](https://huggingface.co/learn/mcp-course/unit1/key-concepts), [MCP Python video](https://www.youtube.com/watch?v=DosHnyq78xY).
- Week 12: [Observable Job Agent](https://github.com/jamwithai/observable-job-agent) — optional evaluation/observability reference.

Implementation references (use docs matching the installed package versions):
- [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview)
- [LangChain tools](https://docs.langchain.com/oss/python/langchain/tools)
- [FastEmbed quickstart](https://qdrant.github.io/fastembed/Getting%20Started/)
- [BGE-small model card](https://huggingface.co/BAAI/bge-small-en-v1.5)
- [pgvector](https://github.com/pgvector/pgvector)
- [Official MCP server tutorial](https://modelcontextprotocol.io/docs/develop/build-server)
- [OWASP sensitive information disclosure](https://genai.owasp.org/llmrisk/llm022025-sensitive-information-disclosure/)
- [Streamlit audio input](https://docs.streamlit.io/develop/api-reference/widgets/st.audio_input)
- [Gemini model list](https://ai.google.dev/gemini-api/docs/models) and [LangChain Gemini integration](https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai)
- [Groq models and quotas](https://console.groq.com/docs/rate-limits)

## 5. Phase-by-phase execution

### Phase 1 — Environment and design (scaffold created; runtime pending)

**Target: 23 Dec, start here.**

- [x] Select stack and define use cases, permissions, and synthetic data.
- [x] Create original project directory, API/UI scaffold, schema, policies, Compose file and dependency manifest.
- [x] Static parse check of Python, TOML and Compose YAML.
- [x] Install Python 3.12 and dependencies (verified in user terminal).
- [x] Install/start Docker Desktop (verified in user terminal).
- [x] Verify database bootstrap and initial API unit test.
- [ ] Verify running API and Streamlit connectivity.
- [ ] Get free-tier API key and test provider availability without transmitting real employee data.

From the ML-Study root:

```sh
cd helpdesk-project/own-helpdesk
uv python install 3.12
cp -n .env.example .env
uv sync --extra dev
uv run pytest
docker compose up --build
```

Open http://localhost:8501 and http://localhost:8000/health. Expected scaffold output: status ok, stage scaffold, agent_ready false. Database is internal to Compose; inspect it using:

```sh
docker compose exec db psql -U helpdesk_dev -d helpdesk
```

Then inspect tables and run `SELECT * FROM leave_balances;`. The initial default credentials are local development placeholders, not production. Configure real API keys only in ignored .env. Do not commit them. Once dependencies resolve successfully, commit the lockfile to the independent submission repository.

**Checkpoint:** API is reachable from UI; PostgreSQL shows the five tables and synthetic records; initial pytest passes. Stop and fix if any fail.

### Phase 2 — Local RAG

**Target: 24 Dec, first session (2–3 focused hours).**

Learn: document chunking, embedding dimensions, cosine distance, metadata, retrieval vs. generation. Revisit Week 6, FastEmbed and pgvector quickstarts.

- [x] Create an independently authored section-aware Markdown loader; eight chunks verified.
- [x] Generate stable document/chunk IDs and metadata. Inspect chunk text before embedding.
- [x] Download BGE-small locally; verify 384 dimensions and higher similarity for relevant leave text (user terminal).
- [x] Ingestion verified in user terminal: eight policy chunks, all 384 dimensions. Upsert rerun check remains optional.
- [x] Exact cosine retrieval in retriever.py verified against live PostgreSQL.
- [x] Nine retrieval questions executed: six supported, three unsupported. Top-1 and top-3: 6/6 on supported questions.
- [x] Observed overlap: lowest relevant score 0.6094, highest unsupported top score 0.6468; a threshold alone is inadequate.
- [ ] Implement evidence sufficiency checks using actual retrieved content.
- [x] Live Gemini answered annual leave with actual citation and abstained for pets policy (user terminal).
- [ ] Add tests for deterministic chunk IDs, idempotency, expected top results, no evidence and citation mismatch.

Suggested files: helpdesk/rag/ingest.py, embeddings.py, retriever.py, citations.py.

**Checkpoint:** A leave-policy question and an IT-access question return the real relevant chunks; a pets-policy query produces an abstention, not an invented policy. Explain why pgvector is used and why vectors aren't generated by the LLM.

### Phase 3 — MCP and PostgreSQL access

**Target: 24 Dec, second session (2–3 focused hours).**

Learn: host vs client vs server, tool schemas, discovery/invocation, transport (stdio), parameterized queries, trusted principal and least privilege. Revisit Week 11 only.

- [x] Real private stdio FastMCP server and client discover and invoke get_leave_balance.
- [x] Typed get_leave_balance uses parameterized function call and returns structured balances and date.
- [x] Enforced self/direct-report access in the database lookup function; validated IDs and types.
- [ ] Establish server-side demo identity; do not treat the user's prompt as authentication.
- [x] MCP employee reader can execute only the scoped lookup function and cannot SELECT employees directly.
- [x] Separate policy-reader role tested: cannot select employee records or modify policy chunks.
- [ ] Optional ticket-write role only if bonus is pursued.
- [x] Private stdio subprocess gets principal from trusted host environment, not tool arguments.
- [ ] Bind principal to verified demo API session during integration; CLI caller flag is simulation only.
- [x] All five real MCP authorization cases passed, plus direct table SELECT denied for runtime role. Total 25 tests passed with integration enabled.
- [ ] Document transport and trust boundaries, including why real SSO is out of scope.

Suggested files: helpdesk/mcp_tools/server.py, client.py, employee_repository.py; data migration for roles.

**Checkpoint:** Actual MCP client discovers and invokes a real tool. Positive and negative authorization cases pass without using the LLM. Explain MCP versus ordinary Python function calling.

### Phase 4 — LangGraph integration

**Target: 25 Dec, first session (2–3 focused hours).**

Learn: state, nodes, edges, conditional routing, tool messages, structured output. Revisit Week 9 and LangGraph overview.

- [x] Define graph state for trusted identity, sanitized text, route, results, status and citations; voice channel pending.
- [x] Policy, employee, combined, clarify and refusal paths implemented; structured intent output used.
- [x] Connect RAG and MCP adapters, with caller/target kept out of model-generated tool arguments.
- [ ] Integrate provisional free LLM only after a small tool/structured-output capability test.
- [x] Combined response initially returned partial. Canonical planned-leave policy query retrieved the correct section first (0.7618); live Gemini re-test returned balance and planned-absence citation.
- [x] Bounded graph, model timeouts/retries and generic unavailable status implemented. Live provider unavailability observed; underlying cause not established.
- [x] Add POST /chat with server-bound synthetic demo session and Streamlit text interface.
- [x] Corrected combined query verified with live Gemini; API healthy and authenticated chat returned balance.
- [ ] User browser chat verification.
- [x] User live policy, employee, cross-record denial and out-of-domain tests passed. Combined initially partial. 37 automated tests pass including API sessions and real MCP integration.

Suggested files: helpdesk/agent/state.py, graph.py, prompts.py, provider.py; helpdesk/api.py.

**Checkpoint:** End-to-end policy-only, employee-only and combined question succeed. The mixed question for E202 uses 12 days plus the 14-day notice policy. No unauthorized tool call can succeed. Explain why LangGraph is useful compared with one prompt.

### Phase 5 — Guardrails, evaluation and optional tickets

**Target: 25 Dec, second session (2–3 focused hours).**

Learn: direct and indirect prompt injection, scope classification, PII masking, authorization vs model instructions, groundedness. Read OWASP security guidance; revisit Week 7.

- [x] Input limits, PII redaction, deterministic injection screening and structured scope routing implemented and tested; patterns are fallible.
- [x] Suspicious document chunk filter and PII sanitization tested before evidence selection; permissions independent of model output.
- [x] Typed leave lookup with fixed tool name, explicit target extraction and trusted caller; authorization checked independently of routing.
- [x] Output redaction and actual source ID validation implemented and tested; unsupported question abstains.
- [ ] Avoid raw PII, prompts and audio in logs; do not expose secrets. Test email and phone redaction with synthetic data.
- [x] Automated and live injection, abstention, out-of-scope and authorization cases executed, including direct-call DB permission tests.
- [ ] Bonus only after requirements pass: ticket preview + explicit confirmation + idempotent scoped write; no duplicate on retries.
- [x] Executed live evaluation and preserved initial/revised outcomes in docs.

Suggested files: helpdesk/security/input.py, privacy.py, permissions.py, output.py; tests/test_security.py, tests/test_agent.py.

**Checkpoint:** Fail-safe behavior in negative tests, including rejection of unauthorized requests even when classifier misses something. Do not claim perfect injection protection. Primary goal is reliable data boundaries and transparent limitations.

### Phase 6 — Voice and UI

**Target: 26 Dec, first session (1–2 focused hours).**

Learn: transcription, WAV audio, text channel reuse, TTS playback. Revisit Week 12 only if needed.

- [ ] Test STT and TTS availability on free plan using non-sensitive synthetic inputs.
- [x] Build push-to-talk with Streamlit audio_input and audio playback; no realtime duplex necessary.
- [x] Send audio to FastAPI with format/length limits, then transcribe.
- [x] Feed normalized transcript through exact same guarded text function.
- [x] Return checked text, actual sources and synthesized checked audio; no raw model response sent to TTS.
- [x] Show transcripts, actual citations, response status; prevent duplicate requests on UI reruns.
- [x] Add mocked voice transport/refusal tests and provider error handling. Mic permission and audible playback need live browser testing.
- [ ] Make interface simple, legible, professional, without a separate frontend stack.

Suggested files: helpdesk/voice/stt.py, tts.py, frontend/app.py.

**Checkpoint:** Speak a real sample question, see the transcript, receive and hear the guarded answer. Speak an injection and see/hear refusal. Text and voice use the same logic.

### Phase 7 — Submission and demo

**Target: 26 Dec, final session. 27 Dec is contingency, not a planned development day.**

- [x] Clean Compose startup verified on user host: fresh DB/cache volumes, bootstrap exit 0, 8 chunks, API/DB healthy, UI started.
- [x] 52 automated tests pass both locally and inside clean Compose API container (5.63 s), including real MCP integration; voice tests mock speech providers.
- [x] Executed 13 live text questions twice, including both injection attempts and unsupported policy; actual output in README and docs.
- [ ] Confirm and record real voice exchange.
- [x] README revised for actual architecture, automated bootstrap, local setup, permission model, real evaluation and limitations.
- [ ] Review repository for secrets, real PII, raw recordings, logs, caches and reference code. Inspect staged content before publishing. Use a separate repository containing only own-helpdesk, not all of ML-Study or your friend's folder.
- [ ] Record Loom under 5 minutes: visual architecture (40s), show policy answer + citation (40s), real MCP query + permission denial (45s), injection + unsupported answer (40s), voice exchange (45s), testing and trade-offs (40s). Leave margin for transitions.
- [ ] Test GitHub and Loom links in viewer-access mode.
- [ ] Email assignment recipient with links and genuine hardest part / improvement lines. Verify sent status yourself.

**Checkpoint:** Every mandatory requirement demonstrated; reviewer can reproduce it, and you can explain the design without reading from a script.

## 6. Time and scope discipline

| Date | Primary outcome |
|---|---|
| 23 Dec evening | Scaffold, runtime setup and free-tier availability checks |
| 24 Dec | Working independent RAG and MCP paths |
| 25 Dec | Agent integration and protected text answers |
| 26 Dec | Voice, tests, Compose, README, Loom, submit |
| 27 Dec | Only contingency; do not assume end-of-day cutoff |

Estimates are planning assumptions, not guaranteed durations. If time is short, prioritize text RAG + real MCP, security, voice and required recorded tests, then Compose. Skip bonus ticket, advanced audit UI, realtime voice, multi-agent design, reranking, fine-tuning and cloud deployment. Keep a working minimal vertical slice before polishing. A local embedding model download or API quota can require contingency time.

## 7. Working log template

Add one entry after each session to this file or to a dedicated progress log:

| Date | Phase | What I built/learned | Evidence (test/command/output) | Blocker | Next task |
|---|---|---|---|---|---|
| 23 Dec | 1 | Scaffold and design created | Python/TOML/YAML static parse | Python 3.12 download blocked, Docker not found | Install runtime, run clean boot |

After every session, ask yourself: What part of the request is deterministic? What does the LLM decide? What can the MCP tool access? Where does authorization happen? How would I detect a fabricated answer? What failed, and how do I know?

## 8. Interview readiness

By the end, explain freely:
- Why RAG rather than fine-tuning? Why split structured vs unstructured data?
- How does embedding similarity retrieve context, and how did you evaluate retrieval?
- What is MCP and why isn't direct DB access by the LLM safe?
- What do LangGraph state and conditional edges represent?
- How are scope, prompt injection, redaction and authorization distinct?
- What happens on no evidence, invalid input, an unavailable provider and rate limit?
- Why is a demo session not production authentication?
- Why does voice use the same processing path rather than a second agent?
- What exact test demonstrated each requirement? What would you improve?

**Start now:** Live voice verification, clean Compose boot and container tests have passed. Initial recorded demo is 6:46; shorten to under five minutes before submission. Thirteen real HTTP tests ran twice (initial 9/13, revised 11/13), with a more explicit routing prompt resolving the initial policy-routing errors. Targeted retry passed 1/2: case 13 recovered; unrelated movie request (passed in initial run) remained unavailable. Underlying cause unknown. All 52 automated tests passed including live MCP integration. Review actual answers and limitations, then publish a separate repository and record the Loom. GitHub publication verified; submission email not sent.

## GitHub publication (24 Dec 2026)

- [x] Published [oldhero07/employee-helpdesk-agent](https://github.com/oldhero07/employee-helpdesk-agent) as a separate public repository on main. Verified the cleaned public snapshot (47 files, one `Initial commit`, `57027e2` after README voice verification update). Extra docs were removed from GitHub; the required evaluation answers remain in README. Local notes remain intact. Real .env, caches, friend reference project and internal planning/submission notes were not exported. Publication used a separate clean snapshot, not the parent ML-Study Git history; future local changes must be explicitly synchronized to the published repo.
- [x] Live mic input and audible output confirmed by Himesh; public README updated.
- [ ] Original recording verified as 6:46 and publicly viewable via Drive. Shorten to under 5 minutes, ideally upload to Loom, then send the submission.
