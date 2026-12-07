"""Day 2: the same RAG logic as ask.py, served as a web API.

Run locally:  uvicorn api:app --app-dir rag --reload
Then open:    http://localhost:8000/docs
"""
import os

from fastapi import FastAPI
from pydantic import BaseModel, Field

import config
from ask import answer, retrieve

app = FastAPI(title="OpsPilot", version="0.4.0", description="On-call runbook assistant")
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
    """Liveness check. Kubernetes will call this on Day 3 to know the app is up."""
    return {"status": "ok", "auth": config.auth_mode(), "version": os.getenv("APP_VERSION", "dev")}


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    """Retrieve the top runbook chunks, then answer from them only."""
    chunks = retrieve(request.question, client)
    text, tokens = answer(request.question, chunks, client)
    return AskResponse(
        answer=text,
        sources=[Source(source=c["source"], section=c["section"]) for c in chunks],
        tokens=tokens,
    )
