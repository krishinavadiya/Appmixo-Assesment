from fastapi.testclient import TestClient
from app.main import app
from app.api import routes

client = TestClient(app)


def test_ask_rejects_short_or_whitespace_input():
    assert client.post("/ask", json={"question": "hi"}).status_code == 422
    assert client.post("/ask", json={"question": "   "}).status_code == 422


def test_ask_returns_sanitized_503_on_dependency_failure(monkeypatch):
    def fail(_q):
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    monkeypatch.setattr(routes, "answer_question", fail)
    res = client.post("/ask", json={"question": "What is a Kubernetes Pod?"})
    assert res.status_code == 503
    assert "OPENAI_API_KEY" not in res.json()["detail"]
    assert "unavailable" in res.json()["detail"].lower()


def test_ask_returns_500_on_unexpected_error(monkeypatch):
    def fail(_q):
        raise ValueError("unexpected bug")

    monkeypatch.setattr(routes, "answer_question", fail)
    res = client.post("/ask", json={"question": "What is a Kubernetes Pod?"})
    assert res.status_code == 500
    assert "unexpected bug" not in res.json()["detail"]


def test_ask_returns_200_on_valid_answer(monkeypatch):
    monkeypatch.setattr(
        routes,
        "answer_question",
        lambda q: {"answer": "A Pod [Source 1].", "refused": False, "refusal_reason": None, "sources": []},
    )
    res = client.post("/ask", json={"question": "  What is a Pod?  "})
    assert res.status_code == 200
    assert res.json()["answer"] == "A Pod [Source 1]."
