"""The OpsPilot web API: the same RAG logic as ask.py, served over HTTP.

Run locally:  uvicorn api:app --app-dir rag --reload
Then open:    http://localhost:8000/docs

Day 6 adds two ML endpoints: /triage (which team owns this incident?) and /anomaly (are these
node metrics unusual?). Both can hand over to the RAG answer, so ML and runbooks work together.
"""
import os
import time

import fastapi
from pydantic import BaseModel, Field

import config
import mlmodels
import telemetry
from ask import FALLBACK, answer, retrieve

# Turn on tracing BEFORE the app is created, so every request is recorded.
TELEMETRY_ON = telemetry.setup()

# "fastapi.FastAPI" is looked up here, after setup(), so the traced version of the class is used.
app = fastapi.FastAPI(title="OpsPilot", version="0.6.0", description="On-call runbook assistant")
client = config.openai_client()  # created once at startup, reused for every request


class AskRequest(BaseModel):
    question: str = Field(min_length=5, max_length=500, examples=["VMSS instances unhealthy, what do I check?"])


class Source(BaseModel):
    source: str
    section: str


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
    tokens: int


class TriageRequest(BaseModel):
    text: str = Field(min_length=10, max_length=1000,
                      examples=["Checkout site returns 502 Bad Gateway for most users since 9am"])
    ask_runbook: bool = True  # also answer from the runbooks when the model is confident


class TriageResponse(BaseModel):
    category: str
    team: str
    confidence: float
    needs_human: bool
    runbook: AskResponse | None = None


class MetricPoint(BaseModel):
    cpu_pct: float = Field(ge=0, le=100)
    mem_pct: float = Field(ge=0, le=100)
    disk_pct: float = Field(ge=0, le=100)
    net_mbps: float = Field(ge=0)


class AnomalyRequest(BaseModel):
    node: str = Field(min_length=1, max_length=100, examples=["aks-node-0"])
    points: list[MetricPoint] = Field(min_length=3, max_length=288)  # oldest first, 5 minutes apart
    ask_runbook: bool = False


class AnomalyResponse(BaseModel):
    node: str
    points: int
    anomalies: int
    alert: bool
    latest_score: float
    suspect_metric: str | None
    suggested_question: str | None
    runbook: AskResponse | None = None


def require_model(bundle, name: str) -> None:
    """503 = "the service is up, but this part is not available": the image was built without the model."""
    if bundle is None:
        raise fastapi.HTTPException(status_code=503, detail=f"The {name} model is not loaded in this build")


@app.get("/health")
def health() -> dict:
    """Liveness check for Kubernetes probes and the pipeline's smoke test."""
    return {
        "status": "ok",
        "auth": config.auth_mode(),
        "version": os.getenv("APP_VERSION", "dev"),
        "telemetry": "on" if TELEMETRY_ON else "off",
        "ml": "on" if "off" not in mlmodels.status().values() else "off",
        "models": mlmodels.status(),
    }


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    """Retrieve the top runbook chunks, then answer from them only. Records timings and tokens."""
    return run_rag(request.question)


def run_rag(question: str) -> AskResponse:
    """The RAG flow, shared by /ask, /triage and /anomaly."""
    with telemetry.tracer.start_as_current_span("rag.ask") as span:
        start = time.perf_counter()
        chunks = retrieve(question, client)
        retrieved = time.perf_counter()
        text, tokens = answer(question, chunks, client)
        done = time.perf_counter()

        span.set_attribute("rag.retrieval_ms", round((retrieved - start) * 1000))
        span.set_attribute("rag.llm_ms", round((done - retrieved) * 1000))
        span.set_attribute("rag.tokens", tokens)
        span.set_attribute("rag.chunks", len(chunks))
        span.set_attribute("rag.top_source", chunks[0]["source"] if chunks else "none")
        span.set_attribute("rag.fallback", "yes" if FALLBACK[:20] in text.replace("’", "'") else "no")
        span.set_attribute("rag.question_chars", len(question))

    return AskResponse(
        answer=text,
        sources=[Source(source=c["source"], section=c["section"]) for c in chunks],
        tokens=tokens,
    )


@app.post("/triage", response_model=TriageResponse)
def triage(request: TriageRequest) -> TriageResponse:
    """Predict the owning team. If the model is confident, also answer from the runbooks."""
    require_model(mlmodels.triage_bundle, "triage")
    with telemetry.tracer.start_as_current_span("ml.triage") as span:
        result = mlmodels.triage(request.text)
        span.set_attribute("ml.category", result["category"])
        span.set_attribute("ml.confidence", result["confidence"])
        span.set_attribute("ml.needs_human", "yes" if result["needs_human"] else "no")
        span.set_attribute("ml.model_version", mlmodels.status()["triage"])

    runbook = run_rag(request.text[:500]) if request.ask_runbook and not result["needs_human"] else None
    return TriageResponse(**result, runbook=runbook)


@app.post("/anomaly", response_model=AnomalyResponse)
def anomaly(request: AnomalyRequest) -> AnomalyResponse:
    """Score recent node metrics. On an alert, optionally ask the runbooks what to do."""
    require_model(mlmodels.anomaly_bundle, "anomaly")
    rows = [[p.cpu_pct, p.mem_pct, p.disk_pct, p.net_mbps] for p in request.points]
    with telemetry.tracer.start_as_current_span("ml.anomaly") as span:
        result = mlmodels.detect(rows)
        span.set_attribute("ml.node", request.node)
        span.set_attribute("ml.alert", "yes" if result["alert"] else "no")
        span.set_attribute("ml.anomalies", result["anomalies"])
        span.set_attribute("ml.suspect_metric", result["suspect_metric"] or "none")
        span.set_attribute("ml.model_version", mlmodels.status()["anomaly"])

    runbook = run_rag(result["suggested_question"]) if request.ask_runbook and result["alert"] else None
    return AnomalyResponse(node=request.node, **result, runbook=runbook)
