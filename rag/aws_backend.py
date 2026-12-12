"""Day 7: the AWS side of the RAG. Same jobs as on Azure, different services.

    Azure (Days 1-6)                      AWS (Day 7)
    text-embedding-3-small (Foundry)  ->  Titan Text Embeddings V2 (Bedrock)
    Azure AI Search, hybrid search    ->  S3 Vectors, vector search
    gpt-5-mini (Foundry)              ->  Amazon Nova 2 Lite (Bedrock, Converse API)
    workload identity / az login      ->  IAM role / aws login

ask.py, ingest.py and api.py call these functions when OPSPILOT_CLOUD=aws. No keys anywhere:
boto3 finds credentials by itself (the Lambda function's role, the pipeline's OIDC role, or your aws login).
"""
import json

import boto3
from botocore.config import Config

import config

_clients: dict = {}
# New AWS accounts get low Bedrock request limits. "adaptive" retries wait and slow down by themselves
# when AWS answers "too many requests", instead of failing after 2 quick retries.
_RETRIES = Config(retries={"max_attempts": 10, "mode": "adaptive"})


def _client(name: str):
    """One boto3 client per service, created on first use and reused (creating them is slow)."""
    if name not in _clients:
        _clients[name] = boto3.client(name, region_name=config.AWS_REGION, config=_RETRIES)
    return _clients[name]


# ---------- Embeddings: Titan Text Embeddings V2 ----------
def embed(texts: list[str]) -> list[list[float]]:
    """One vector of 1,024 numbers per text. Titan takes one text per call, so we loop."""
    vectors = []
    for text in texts:
        response = _client("bedrock-runtime").invoke_model(
            modelId=config.BEDROCK_EMBED_MODEL,
            body=json.dumps({"inputText": text, "dimensions": config.EMBEDDING_DIMENSIONS, "normalize": True}),
        )
        vectors.append(json.loads(response["body"].read())["embedding"])
    return vectors


# ---------- Retrieval: S3 Vectors ----------
def retrieve(question: str) -> list[dict]:
    """Vector search only (no keyword part like Azure's hybrid search). Returns the same fields as Azure."""
    response = _client("s3vectors").query_vectors(
        vectorBucketName=config.VECTOR_BUCKET,
        indexName=config.VECTOR_INDEX,
        queryVector={"float32": embed([question])[0]},
        topK=config.TOP_K,
        returnMetadata=True,
        returnDistance=True,
    )
    chunks = []
    for match in response["vectors"]:
        meta = match["metadata"]
        chunks.append({
            "title": meta["title"],
            "section": meta["section"],
            "content": meta["content"],
            "source": meta["source"],
            "@search.score": 1 - match["distance"],  # cosine distance -> similarity, higher is better
        })
    return chunks


# ---------- Answering: Amazon Nova 2 Lite through the Converse API ----------
def chat(system_prompt: str, user_message: str) -> tuple[str, int]:
    """Converse is Bedrock's one API for every chat model: swap the model ID, keep the code."""
    response = _client("bedrock-runtime").converse(
        modelId=config.BEDROCK_CHAT_MODEL,
        system=[{"text": system_prompt}],
        messages=[{"role": "user", "content": [{"text": user_message}]}],
        inferenceConfig={"maxTokens": 1000},
    )
    blocks = response["output"]["message"]["content"]
    text = "\n".join(block["text"] for block in blocks if "text" in block)  # skip any reasoning blocks
    return text, response["usage"]["totalTokens"]


# ---------- Indexing: called by ingest.py ----------
def ingest(chunks: list[dict]) -> None:
    """Embed every chunk and upload it. Re-running replaces chunks and removes ones that no longer exist."""
    vectors = embed([c["content"] for c in chunks])
    print(f"Embedded {len(chunks)} chunks ({len(vectors[0])} numbers each)")

    s3vectors = _client("s3vectors")
    items = [{
        "key": chunk["id"],
        "data": {"float32": vector},
        # content is "non-filterable" in the index (see infra-aws/vectors.tf): stored, returned, never filtered on
        "metadata": {k: chunk[k] for k in ("title", "section", "content", "source", "category", "severity")},
    } for chunk, vector in zip(chunks, vectors)]
    for start in range(0, len(items), 100):
        s3vectors.put_vectors(vectorBucketName=config.VECTOR_BUCKET, indexName=config.VECTOR_INDEX,
                              vectors=items[start:start + 100])
    print(f"Uploaded {len(items)} chunks to {config.VECTOR_BUCKET}/{config.VECTOR_INDEX}")

    # Remove chunks from runbooks (or sections) that were deleted since the last run.
    wanted = {item["key"] for item in items}
    stale, token = [], None
    while True:
        page = s3vectors.list_vectors(vectorBucketName=config.VECTOR_BUCKET, indexName=config.VECTOR_INDEX,
                                      **({"nextToken": token} if token else {}))
        stale += [v["key"] for v in page.get("vectors", []) if v["key"] not in wanted]
        token = page.get("nextToken")
        if not token:
            break
    if stale:
        s3vectors.delete_vectors(vectorBucketName=config.VECTOR_BUCKET, indexName=config.VECTOR_INDEX, keys=stale)
        print(f"Removed {len(stale)} old chunks")
