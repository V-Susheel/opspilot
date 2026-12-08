"""Tests for the web API. Azure is replaced by fakes, so these run anywhere, for free."""
from fastapi.testclient import TestClient

import api

client = TestClient(api.app)


def fake_retrieve(question, openai_client):
    return [{"source": "vmss-unhealthy-instances.md", "section": "Fix", "content": "Restart it.", "title": "VMSS"}]


def fake_answer(question, chunks, openai_client):
    return "1. Restart the instance [1]", 123


def test_health_reports_ok_and_auth_mode():
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["auth"] == "keys"  # conftest sets fake keys


def test_ask_returns_answer_and_sources(monkeypatch):
    monkeypatch.setattr(api, "retrieve", fake_retrieve)
    monkeypatch.setattr(api, "answer", fake_answer)

    response = client.post("/ask", json={"question": "VMSS unhealthy, what do I check?"})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"].startswith("1. Restart")
    assert body["sources"] == [{"source": "vmss-unhealthy-instances.md", "section": "Fix"}]
    assert body["tokens"] == 123


def test_too_short_question_is_rejected():
    response = client.post("/ask", json={"question": "hi"})
    assert response.status_code == 422


def test_health_reports_telemetry_off_without_connection_string():
    assert client.get("/health").json()["telemetry"] == "off"
