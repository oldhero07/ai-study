from fastapi.testclient import TestClient
from helpdesk.api import app


def test_health_reports_scaffold_not_agent_ready():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok", "stage": "scaffold", "agent_ready": False
    }
