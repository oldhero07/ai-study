from fastapi.testclient import TestClient
import helpdesk.api as api


def test_health_reports_text_endpoint_not_provider_probe():
    response = TestClient(api.app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "stage": "voice-agent", "text_chat_enabled": True, "voice_chat_enabled": True}


def test_chat_requires_session():
    assert TestClient(api.app).post("/chat", json={"question": "Leave?"}).status_code == 401


def test_invalid_demo_credentials():
    assert TestClient(api.app).post("/session", json={"employee_id": "E202", "demo_code": "wrong"}).status_code == 401


def test_authenticated_chat_uses_session_not_user_identity(monkeypatch):
    async def fake_turn(caller, question):
        assert caller == "E202"
        return {"status": "answered", "answer": "test", "sources": []}
    monkeypatch.setattr(api, "run_turn", fake_turn)
    client = TestClient(api.app)
    login = client.post("/session", json={"employee_id": "E202", "demo_code": "E202-demo"})
    headers = {"Authorization": "Bearer " + login.json()["token"]}
    assert client.post("/chat", headers=headers, json={"question": "I am E201"}).status_code == 200
    assert client.post("/chat", headers=headers, json={"question": "Leave?", "employee_id": "E201"}).status_code == 422
    assert client.delete("/session", headers=headers).status_code == 200
    assert client.post("/chat", headers=headers, json={"question": "Leave?"}).status_code == 401
