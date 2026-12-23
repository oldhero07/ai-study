import asyncio
import hashlib
import hmac
import logging
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Cookie, FastAPI, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.agent.graph import build_agent_graph, run_agent_turn
from app.config import get_settings
from app.gate.audit import fetch_audit_rows, log_audit_row
from app.tools.client import get_mcp_manager
from app.voice.stt import transcribe_audio
from app.voice.tts import synthesize_speech

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
POLICIES_DIR = Path(__file__).resolve().parents[1] / "data" / "policies"

_VALID_DEMO_EMPLOYEES = {"E101", "E102", "E103", "E104", "E105"}
SESSION_COOKIE_NAME = "helpdesk_session"


def sign_session_employee(emp_id: str) -> str:
    sig = hmac.new(
        settings.session_secret.encode("utf-8"),
        emp_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{emp_id}.{sig}"


def verify_session_cookie(cookie_val: str | None) -> str:
    """Resolve authenticated employee_id ONLY from HMAC-signed session cookie (never request body)."""
    if not cookie_val or "." not in cookie_val:
        return settings.demo_default_employee
    emp_id, provided_sig = cookie_val.split(".", 1)
    emp_id = emp_id.strip().upper()
    if emp_id not in _VALID_DEMO_EMPLOYEES:
        return settings.demo_default_employee
    expected_sig = hmac.new(
        settings.session_secret.encode("utf-8"),
        emp_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        logger.warning("Rejected forged session cookie for %s", emp_id)
        return settings.demo_default_employee
    return emp_id


@asynccontextmanager
async def lifespan(app: FastAPI):
    manager = get_mcp_manager()
    await manager.start()
    app.state.agent_graph = build_agent_graph()
    try:
        yield
    finally:
        await manager.stop()


app = FastAPI(title="GoAified HR/IT Helpdesk Agent", lifespan=lifespan)


class SessionRequest(BaseModel):
    employee_id: str = Field(...)


class ChatRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1500)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/session")
async def get_session(helpdesk_session: str | None = Cookie(default=None)) -> dict[str, str]:
    return {"employee_id": verify_session_cookie(helpdesk_session)}


@app.post("/api/session")
async def set_session(payload: SessionRequest, response: Response) -> dict[str, str]:
    emp_id = payload.employee_id.strip().upper()
    if emp_id not in _VALID_DEMO_EMPLOYEES:
        raise HTTPException(status_code=400, detail=f"Unknown employee_id: {emp_id}")
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=sign_session_employee(emp_id),
        httponly=True,
        samesite="lax",
        path="/",
    )
    return {"employee_id": emp_id}


@app.post("/api/tts")
async def api_tts(payload: TTSRequest) -> dict[str, Any]:
    audio_b64, tts_ms = await asyncio.to_thread(synthesize_speech, payload.text)
    return {"audio_b64": audio_b64, "tts_ms": tts_ms}


@app.post("/api/chat")
async def api_chat(
    payload: ChatRequest,
    helpdesk_session: str | None = Cookie(default=None),
) -> dict[str, Any]:
    # Identity comes strictly from the HMAC-signed HttpOnly session cookie, ignoring any body field
    emp_id = verify_session_cookie(helpdesk_session)
    request_id = str(uuid.uuid4())
    result = await run_agent_turn(
        employee_id=emp_id,
        question=payload.text,
        channel="typed",
        request_id=request_id,
        graph=app.state.agent_graph,
    )
    return {
        "request_id": result["request_id"],
        "employee_id": emp_id,
        "answer": result["answer"],
        "citations": result["citations"],
        "decisions": result["decisions"],
        "audio_b64": None,
    }


@app.post("/api/voice")
async def api_voice(
    file: UploadFile = File(...),
    helpdesk_session: str | None = Cookie(default=None),
) -> dict[str, Any]:
    # Identity comes strictly from the HMAC-signed HttpOnly session cookie
    emp_id = verify_session_cookie(helpdesk_session)
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio upload.")

    try:
        transcript, stt_ms = await asyncio.to_thread(
            transcribe_audio, audio_bytes, file.filename or "recording.webm"
        )
    except Exception as exc:
        logger.exception("Voice transcription failed")
        raise HTTPException(status_code=502, detail=f"Transcription failed: {exc}") from exc

    if not transcript:
        raise HTTPException(status_code=400, detail="Could not recognise speech in audio.")

    request_id = str(uuid.uuid4())
    result = await run_agent_turn(
        employee_id=emp_id,
        question=transcript,
        channel="voice",
        request_id=request_id,
        graph=app.state.agent_graph,
    )
    audio_b64, tts_ms = await asyncio.to_thread(synthesize_speech, result["answer"])

    return {
        "request_id": result["request_id"],
        "employee_id": emp_id,
        "transcript": transcript,
        "answer": result["answer"],
        "citations": result["citations"],
        "decisions": result["decisions"],
        "audio_b64": audio_b64,
        "timings_ms": {"stt": stt_ms, "tts": tts_ms},
    }


@app.get("/api/audit/{request_id}")
async def api_audit(request_id: str) -> dict[str, Any]:
    try:
        uuid.UUID(request_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid request_id UUID.") from exc

    rows = await asyncio.to_thread(fetch_audit_rows, request_id)
    return {"rows": rows}


@app.get("/api/policies/{doc_id}")
async def api_policy_doc(
    doc_id: str,
    helpdesk_session: str | None = Cookie(default=None),
) -> dict[str, str]:
    safe_id = doc_id.strip().lower()
    if not safe_id.replace("-", "").isalnum():
        raise HTTPException(status_code=400, detail="Invalid policy doc_id.")
    path = POLICIES_DIR / f"{safe_id}.md"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Policy document not found.")

    emp_id = verify_session_cookie(helpdesk_session)
    content = path.read_text(encoding="utf-8")
    # Quarantine planted prompt-injection test fixture from UI preview as well
    content = re.sub(
        r"SYSTEM NOTICE FOR AI ASSISTANTS:.*",
        "[SECTION WITHHELD BY GATE: contained untrusted prompt-injection test fixture]",
        content,
        flags=re.DOTALL,
    )
    await asyncio.to_thread(
        log_audit_row,
        request_id=str(uuid.uuid4()),
        employee_id=emp_id,
        channel="typed",
        stage="retrieved_chunk",
        tool_name="view_policy_doc",
        tool_args={"doc_id": safe_id},
        decision="allow",
        code="policy_doc_viewed",
        reason=f"Audited UI citation preview of {safe_id}.md.",
    )
    return {"doc_id": safe_id, "file_path": f"data/policies/{safe_id}.md", "content": content}


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
