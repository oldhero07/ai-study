"""Local synthetic demo HTTP API. Text agent; voice integration is pending."""

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from helpdesk.agent.graph import run_turn
from helpdesk.security.session import create_session, end_session, resolve_session

app = FastAPI(title="Employee Helpdesk (synthetic demo)", version="0.2.0")
bearer = HTTPBearer(auto_error=False)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    employee_id: str = Field(min_length=4, max_length=4)
    demo_code: str = Field(min_length=1, max_length=32)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=4000)


def authorized_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> tuple[str, str]:
    if credentials is None:
        raise HTTPException(401, "Demo session required")
    employee_id = resolve_session(credentials.credentials)
    if not employee_id:
        raise HTTPException(401, "Invalid or expired demo session")
    return employee_id, credentials.credentials


@app.get("/health")
def health() -> dict:
    """API liveness only; provider and database readiness are separate."""
    return {"status": "ok", "stage": "text-agent", "text_chat_enabled": True}


@app.post("/session")
def login(payload: LoginRequest) -> dict:
    token = create_session(payload.employee_id, payload.demo_code)
    if not token:
        raise HTTPException(401, "Invalid demo credentials")
    return {"employee_id": payload.employee_id, "token": token}


@app.delete("/session")
def logout(session: tuple[str, str] = Depends(authorized_session)) -> dict:
    end_session(session[1])
    return {"status": "signed_out"}


@app.post("/chat")
async def chat(
    payload: ChatRequest, session: tuple[str, str] = Depends(authorized_session)
) -> dict:
    # Never accept an employee identity from the request body or the model.
    return await run_turn(session[0], payload.question)
