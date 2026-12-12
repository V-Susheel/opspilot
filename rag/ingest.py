"""Day 1 indexing: read runbooks -> split into chunks -> embed -> upload to Azure AI Search.
Day 7: with OPSPILOT_CLOUD=aws the same chunks are embedded with Bedrock and stored in S3 Vectors.

Run from the repo root:  python rag/ingest.py
Safe to re-run: it deletes and rebuilds the index each time.
"""
import pathlib
import re

from azure.core.exceptions import ResourceNotFoundError
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)

import aws_backend
import config

RUNBOOK_DIR = pathlib.Path(__file__).resolve().parent.parent / "runbooks"


# ---------- 1. Chunk: one chunk per "## " section of each runbook ----------
def find(pattern: str, text: str, default: str) -> str:
    match = re.search(pattern, text, flags=re.MULTILINE)
    return match.group(1).strip() if match else default


def chunk_runbook(path: pathlib.Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    title = find(r"^# (.+)$", text, path.stem)
    category = find(r"^Category:\s*(.+)$", text, "unknown")
    severity = find(r"^Severity:\s*(.+)$", text, "unknown")

    chunks = []
    sections = re.split(r"^## ", text, flags=re.MULTILINE)[1:]  # [0] is the title block
    for i, section in enumerate(sections):
        heading, _, body = section.partition("\n")
        chunks.append({
            "id": f"{path.stem}-{i}",
            "title": title,
            "section": heading.strip(),
            # Repeat the title in every chunk so a "Fix" chunk still says which problem it fixes.
            "content": f"{title}\nSection: {heading.strip()}\n{body.strip()}",
            "source": path.name,
            "category": category,
            "severity": severity,
        })
    return chunks


# ---------- 2. Index schema: what each stored chunk looks like ----------
def build_index() -> SearchIndex:
    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SearchableField(name="title"),
        SimpleField(name="section", type=SearchFieldDataType.String, filterable=True),
        SearchableField(name="content"),  # keyword (BM25) search runs on this
        SimpleField(name="source", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="category", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SimpleField(name="severity", type=SearchFieldDataType.String, filterable=True),
        SearchField(  # vector search runs on this
            name="content_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=config.EMBEDDING_DIMENSIONS,
            vector_search_profile_name="vector-profile",
        ),
    ]
    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name="hnsw")],  # fast approximate nearest-neighbour
        profiles=[VectorSearchProfile(name="vector-profile", algorithm_configuration_name="hnsw")],
    )
    return SearchIndex(name=config.SEARCH_INDEX, fields=fields, vector_search=vector_search)


def main() -> None:
    if config.CLOUD == "aws":
        files = sorted(RUNBOOK_DIR.glob("*.md"))
        chunks = [chunk for path in files for chunk in chunk_runbook(path)]
        print(f"Read {len(files)} runbooks -> {len(chunks)} chunks")
        aws_backend.ingest(chunks)
        return

    credential = config.search_credential()
    index_client = SearchIndexClient(config.SEARCH_ENDPOINT, credential)

    # Recreate the index so a re-run always starts clean.
    try:
        index_client.delete_index(config.SEARCH_INDEX)
        print(f"Deleted old index '{config.SEARCH_INDEX}'")
    except ResourceNotFoundError:
        pass
    index_client.create_index(build_index())
    print(f"Created index '{config.SEARCH_INDEX}'")

    files = sorted(RUNBOOK_DIR.glob("*.md"))
    chunks = [chunk for path in files for chunk in chunk_runbook(path)]
    print(f"Read {len(files)} runbooks -> {len(chunks)} chunks")

    # ---------- 3. Embed: send chunks in batches of 16 ----------
    client = config.openai_client()
    for start in range(0, len(chunks), 16):
        batch = chunks[start:start + 16]
        vectors = config.embed(client, [c["content"] for c in batch])
        for chunk, vector in zip(batch, vectors):
            chunk["content_vector"] = vector
    print(f"Embedded {len(chunks)} chunks ({len(chunks[0]['content_vector'])} numbers each)")

    # ---------- 4. Upload ----------
    search_client = SearchClient(config.SEARCH_ENDPOINT, config.SEARCH_INDEX, credential)
    results = search_client.upload_documents(documents=chunks)
    failed = [r.key for r in results if not r.succeeded]
    if failed:
        raise SystemExit(f"Upload failed for: {failed}")
    print(f"Uploaded {len(chunks)} chunks. Done.")


if __name__ == "__main__":
    main()
