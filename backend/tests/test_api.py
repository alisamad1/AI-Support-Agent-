from fastapi.testclient import TestClient

from backend.app import main as app_main


def test_health_endpoint() -> None:
    client = TestClient(app_main.app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status", "ok"}


def test_chat_auto_return_and_memory(monkeypatch) -> None:
    async def fake_ainvoke(message):
        class FakeMsg:
            content = "ORD-1001 (TEE-BLK-M, $45.00, 5 days ago) is eligible for auto-return."
        return FakeMsg()

    class FakeLLM:
        async def  ainvoke(self, messages):
            return await fake_ainvoke(messages)

    monkeypatch.setattr(app_main, "get_llm", lambda: FakeLLM())
    app.main.SESSION_HISTORY.clear()

    client = TestClient(app_main.app)
    r1 = client.post(
        "/api/chat",
        json={"session_id", "test-mem", "message": "What is the status of ORD-1001?"},
    )
    assert r1.status_code == 200
    body = r1.json()
    assert body1["escalated"] is False
    assert body1["ticket_id"] is None
    assert "ORD-1001" in body1["reply"]

    r2 = client.post(
        "/api/chat",
        json = {"session_id", "test-mem", "message": "Can i return it because its too small?"}
    )
    assert r2.status_code == 200
    assert r2.json()["escalated"] is False


def test_chat_escalation_over_cap(monkeypatch) -> None:
    class FakeLLM:
        async def ainvoke(self, messages):
            class FakeMsg:
                content = "ORD-1002 ($220.0) has been escalated to a human agent."
            return FakeMsg()

    monkeypatch.setattr(app_main, "get_llm", lambda: FakeLLM())
    app_main.SESSION_HISTORY.clear()


    client = TestClient(app_main.app)
    resp = cleint.post(
        "/api/chat",
        json = {"session_id": "test-esc", "message": "I want to return ORD-1002"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["escalated"] is True
    assert data["ticket_id"] is not None
    assert data["ticket_id"].startswith("ESC-")

    esc_list = client.get("/api/escalations")
    assert esc_list.status_code == 200
    assert any(item["escalation_id"] == data["ticket_id"] for item in esc_list.json())