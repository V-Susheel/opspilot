"""Day 7 tests: the AWS backend with fake AWS clients. No AWS account needed, nothing leaves your laptop."""
import io
import json

import aws_backend


class FakeAWS:
    """Pretends to be the bedrock-runtime and s3vectors clients, and remembers what it was asked."""

    def __init__(self):
        self.calls = []
        self.stored = ["aks-node-notready-0", "old-runbook-0"]

    def invoke_model(self, modelId, body):
        self.calls.append(("embed", json.loads(body)))
        return {"body": io.BytesIO(json.dumps({"embedding": [0.1] * 1024}).encode())}

    def query_vectors(self, **kwargs):
        self.calls.append(("query", kwargs))
        meta = {"title": "AKS node NotReady", "section": "Fix", "content": "Cordon the node",
                "source": "aks-node-notready.md"}
        return {"vectors": [{"key": "aks-node-notready-2", "distance": 0.25, "metadata": meta}]}

    def converse(self, **kwargs):
        self.calls.append(("chat", kwargs))
        content = [{"reasoningContent": {"reasoningText": {"text": "thinking..."}}}, {"text": "1. Cordon the node [1]"}]
        return {"output": {"message": {"content": content}}, "usage": {"totalTokens": 321}}

    def put_vectors(self, **kwargs):
        self.calls.append(("put", kwargs))

    def list_vectors(self, **kwargs):
        return {"vectors": [{"key": key} for key in self.stored]}

    def delete_vectors(self, **kwargs):
        self.calls.append(("delete", kwargs))


def use_fake(monkeypatch) -> FakeAWS:
    fake = FakeAWS()
    monkeypatch.setattr(aws_backend, "_client", lambda name: fake)
    return fake


def test_embed_asks_titan_for_normalised_vectors(monkeypatch):
    fake = use_fake(monkeypatch)
    vectors = aws_backend.embed(["disk full"])
    assert len(vectors[0]) == 1024
    assert fake.calls[0][1]["normalize"] is True


def test_retrieve_returns_the_same_fields_as_azure(monkeypatch):
    use_fake(monkeypatch)
    chunk = aws_backend.retrieve("node went dead")[0]
    assert chunk["source"] == "aks-node-notready.md"
    assert chunk["@search.score"] == 0.75        # cosine distance 0.25 -> similarity 0.75


def test_chat_keeps_only_the_answer_text(monkeypatch):
    use_fake(monkeypatch)
    text, tokens = aws_backend.chat("system rules", "question")
    assert text == "1. Cordon the node [1]"     # the reasoning block is not shown to the user
    assert tokens == 321


def test_ingest_uploads_chunks_and_removes_stale_ones(monkeypatch):
    fake = use_fake(monkeypatch)
    chunk = {"id": "aks-node-notready-0", "title": "t", "section": "s", "content": "c", "source": "f.md",
             "category": "kubernetes", "severity": "Sev2"}
    aws_backend.ingest([chunk])
    put = next(kwargs for name, kwargs in fake.calls if name == "put")
    delete = next(kwargs for name, kwargs in fake.calls if name == "delete")
    assert put["vectors"][0]["metadata"]["content"] == "c"
    assert delete["keys"] == ["old-runbook-0"]   # its runbook no longer exists
