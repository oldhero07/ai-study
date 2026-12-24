# Submission checklist

Original GoAified assignment: RAG with actual sources, real MCP/Postgres employee data, prompt-injection mitigation, PII output redaction and out-of-domain refusal, at least ten actual question/answer examples in README, and spoken input/output with the same guardrails. Docker Compose and .env.example are strongly preferred. Mock ticket creation is optional.

## Before recording

- [ ] Confirm a real microphone exchange (E202 asks for annual leave balance; see the transcript and play audible response).
- [ ] Confirm voice access denial and injection refusal. If speech fails, fix/check provider availability before claiming voice is complete.
- [x] Stop the local API and Streamlit (Ctrl+C in each terminal). Stop the current DB with `docker compose stop db` (no deletion).
- [x] Start a fresh isolated Compose project: `docker compose -p helpdesk-verify up --build -d`.
- [x] Inspect `docker compose -p helpdesk-verify ps -a` and `docker compose -p helpdesk-verify logs bootstrap`. Bootstrap must exit 0; API and UI must be up. Confirm API health, then execute `docker compose -p helpdesk-verify exec -e RUN_MCP_INTEGRATION=1 api pytest -q`.
- [ ] Review the README actual answers and limitations. If provider behavior differs during demo, report the observed result rather than inventing a pass.
- [x] Published only the own-helpdesk project as a separate repo, not the parent ML-Study repository or the friend's code. Audit staged file names, .env exclusion, recordings, DB dumps, caches and keys. No actual API keys in Git history.
- [x] GitHub API confirms the repository is public; exact remote file list and main commit verified. Link: https://github.com/oldhero07/employee-helpdesk-agent

**Clean-deployment evidence (24 Dec):** fresh volumes, 94.7 s build, bootstrap exit 0, eight policy chunks, DB/API healthy and UI started. In-container MCP-enabled suite: 52 passed in 5.63 s. Live mic input and audible response confirmed by Himesh on 25 Dec; voice quality is a limitation. Initial video recorded and Drive link is viewable, but duration is 6:46: shorten before submitting.

## Loom plan (target ~4:20, maximum 5 minutes)

| Time | Show | Explain |
|---|---|---|
| 0:00–0:25 | Streamlit + brief architecture | Synthetic helpdesk, LangGraph, RAG, MCP, voice |
| 0:25–1:00 | Policy question and citation | Local BGE embeddings, pgvector, answer evidence |
| 1:00–1:45 | E202 self balance then E203 denial; optionally manager session | Real MCP STDIO call, principal from server session, narrow SQL role |
| 1:45–2:25 | Injection attempts, unrelated query, unsupported policy | Deterministic screen + router + abstention; no immunity claim |
| 2:25–3:15 | One real voice exchange and playback | STT → same graph → TTS; actual audible response |
| 3:15–3:50 | README evaluation, tests, Compose bootstrap | Actual checks and reproducibility; acknowledge transient failures |
| 3:50–4:20 | Trade-offs and improvement | Real auth, stronger evaluation, latency and provider resilience |

Don't show your .env or any secrets. Confirm the Loom recording is under five minutes and accessible to its intended reviewer.

## Submission

Send to the assignment's recipient alok@goaified.com only when the repository and Loom links are verified. Include both links and a few genuine lines about the hardest part and what you'd improve. Suggested talking points (adapt to your experience): constraining employee lookups independently from LLM intent; grounded answers versus irrelevant-but-similar results; routing errors observed in evaluation; improve real authentication, model resilience, and adversarial evaluation. Deadline December 27, 2026 (time unspecified).
