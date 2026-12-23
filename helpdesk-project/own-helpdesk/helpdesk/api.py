"""Initial API boundary; question answering is not implemented yet."""
from fastapi import FastAPI

app = FastAPI(title="Employee Helpdesk", version="0.1.0")


@app.get("/health")
def health() -> dict:
    """Report API liveness, not database or model readiness."""
    return {"status": "ok", "stage": "scaffold", "agent_ready": False}
