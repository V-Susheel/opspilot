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


# ---------- Day 6: ML endpoints. Models are swapped for tiny fakes, so these are instant ----------

class FakeTriageModel:
    classes_ = ["compute", "networking"]

    def __init__(self, probabilities):
        self.probabilities = probabilities

    def predict_proba(self, texts):
        return [self.probabilities]


def test_health_reports_ml_off_when_models_are_missing():
    body = client.get("/health").json()
    assert body["ml"] == "off"
    assert body["models"] == {"triage": "off", "anomaly": "off"}


def test_ml_endpoints_return_503_without_models():
    assert client.post("/triage", json={"text": "Website returns 502 errors"}).status_code == 503


def test_triage_routes_to_team_and_asks_runbook(monkeypatch):
    monkeypatch.setattr(api.mlmodels, "triage_bundle", {"model": FakeTriageModel([0.1, 0.9]), "version": "t1"})
    monkeypatch.setattr(api, "retrieve", fake_retrieve)
    monkeypatch.setattr(api, "answer", fake_answer)

    body = client.post("/triage", json={"text": "Website returns 502 errors"}).json()

    assert body["team"] == "Network team"
    assert body["needs_human"] is False
    assert body["runbook"]["answer"].startswith("1. Restart")


def test_triage_low_confidence_goes_to_a_human_without_runbook(monkeypatch):
    monkeypatch.setattr(api.mlmodels, "triage_bundle", {"model": FakeTriageModel([0.55, 0.45]), "version": "t1"})

    body = client.post("/triage", json={"text": "the coffee machine is broken"}).json()

    assert body["needs_human"] is True
    assert body["runbook"] is None


def test_anomaly_alerts_on_a_cpu_spike(monkeypatch):
    import simulate
    import train_anomaly

    bundle, _ = train_anomaly.train(nodes=train_anomaly.group_by_node(simulate.simulate_metrics()))
    monkeypatch.setattr(api.mlmodels, "anomaly_bundle", {**bundle, "version": "a1"})
    calm = [{"cpu_pct": 35, "mem_pct": 55, "disk_pct": 40, "net_mbps": 60}] * 12
    spike = [{"cpu_pct": 98, "mem_pct": 55, "disk_pct": 40, "net_mbps": 60}] * 3

    body = client.post("/anomaly", json={"node": "aks-node-0", "points": calm + spike}).json()

    assert body["alert"] is True
    assert body["suspect_metric"] == "cpu_pct"
    assert body["runbook"] is None   # ask_runbook defaults to false for /anomaly
