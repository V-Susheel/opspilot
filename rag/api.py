"""The OpsPilot web API: the same RAG logic as ask.py, served over HTTP.

Run locally:  uvicorn api:app --app-dir rag --reload
Then open:    http://localhost:8000/docs
"""
import os
import time

import fastapi
from pydantic import BaseModel, Field

import config
import telemetry
from ask import FALLBACK, answer, retrieve

# Turn on tracing BEFORE the app is created, so every request is recorded.
TELEMETRY_ON = telemetry.setup()

# "fastapi.FastAPI" is looked up here, after setup(), so the traced version of the class is used.
app = fastapi.FastAPI(title="OpsPilot", version="0.5.0", description="On-call runbook assistant")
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


@app.get("/health")
def health() -> dict:
    """Liveness check for Kubernetes probes and the pipeline's smoke test."""
    return {
        "status": "ok",
        "auth": config.auth_mode(),
        "version": os.getenv("APP_VERSION", "dev"),
        "telemetry": "on" if TELEMETRY_ON else "off",
    }


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    """Retrieve the top runbook chunks, then answer from them only. Records timings and tokens."""
    with telemetry.tracer.start_as_current_span("rag.ask") as span:
        start = time.perf_counter()
        chunks = retrieve(request.question, client)
        retrieved = time.perf_counter()
        text, tokens = answer(request.question, chunks, client)
        done = time.perf_counter()

        span.set_attribute("rag.retrieval_ms", round((retrieved - start) * 1000))
        span.set_attribute("rag.llm_ms", round((done - retrieved) * 1000))
        span.set_attribute("rag.tokens", tokens)
        span.set_attribute("rag.chunks", len(chunks))
        span.set_attribute("rag.top_source", chunks[0]["source"] if chunks else "none")
        span.set_attribute("rag.fallback", "yes" if FALLBACK[:20] in text.replace("’", "'") else "no")
        span.set_attribute("rag.question_chars", len(request.question))

    return AskResponse(
        answer=text,
        sources=[Source(source=c["source"], section=c["section"]) for c in chunks],
        tokens=tokens,
    )
