from fastapi.testclient import TestClient

from backend.app import main as app_main

EVAL_CASES = [
    {
        "id": "auto_return_eligible",
        "session_id": "eval-1",
        "message": "Can I return ORD-1001?",
        "expected_escalated": False,
        "expect_ticket": False,
    },
    {
        "id": "high_value_escalation",
        "session_id": "eval-2",
        "message": "I want to return ORD-1002",
        "expected_escalated": True,
        "expect_ticket": True,
    },
    {
        "id": "expired_window_rejection",
        "session_id": "eval-3",
        "message": "I want to return ORD-1003",
        "expected_escalated": False,
        "expect_ticket": False,
    },
]


def test_policy_eval_suite(monkeypatch) -> None:
    class FakeLLM:
        async def ainvoke(self, messages):
            prompt = messages[-1].content
            class FakeMsg:
                content = f"Evaluated context: {prompt[:180]}"
            return FakeMsg()

    monkeypatch.setattr(app_main, "get_llm", lambda: FakeLLM())
    app_main.SESSION_HISTORY.clear()

    client = TestClient(app_main.app)
    for case in EVAL_CASES:
        resp = client.post(
            "/api/chat",
            json={"session_id": case["session_id"], "message": case["message"]},
        )
        assert resp.status_code == 200, f"{case['id']} failed with {resp.text}"
        data = resp.json()
        assert data["escalated"] is case["expected_escalated"], case["id"]
        if case["expect_ticket"]:
            assert data["ticket_id"] is not None, case["id"]
        else:
            assert data["ticket_id"] is None, case["id"]

        traces = client.get(f"/api/sessions/{case['session_id']}/traces")
        assert traces.status_code == 200
        steps = [t.get("step") for t in traces.json()]
        assert "receive_message" in steps, case["id"]
        assert "llm_response" in steps, case["id"]