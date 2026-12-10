"""Day 1 answering: question -> embed -> hybrid search -> chat model answers from sources only.

Run from the repo root:  python rag/ask.py "VMSS instances unhealthy in East US, what do I check?"
"""
import sys

from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery

import config

FALLBACK = "I don't have a runbook for that. Escalate to the owning team."

SYSTEM_PROMPT = f"""You are OpsPilot, an assistant for on-call cloud engineers.
Rules:
- Answer ONLY from the numbered sources in the user message.
- Cite the source number after each step, like [1] or [2].
- Keep the answer short: numbered steps an engineer can follow.
- If the sources do not answer the question, reply exactly:
  "{FALLBACK}"
- Use the fallback too when the question is about a product, system or service that the
  sources do not cover, even if some words match. Never stitch an answer together from
  loosely related sources.
- Never invent commands, resource names or numbers."""


def retrieve(question: str, client) -> list[dict]:
    """Hybrid search: keyword match on the text + vector match on the meaning."""
    vector = config.embed(client, [question])[0]
    search_client = SearchClient(config.SEARCH_ENDPOINT, config.SEARCH_INDEX, config.search_credential())
    results = search_client.search(
        search_text=question,  # keyword part
        vector_queries=[VectorizedQuery(  # vector part
            vector=vector, k_nearest_neighbors=50, fields="content_vector"  # wide net, then RRF picks top 3
        )],
        select=["title", "section", "content", "source"],
        top=config.TOP_K,
    )
    return list(results)


def answer(question: str, chunks: list[dict], client) -> tuple[str, int]:
    """Send the question plus the retrieved chunks to the chat model."""
    sources = "\n\n".join(
        f"[{n}] {c['source']} ({c['section']})\n{c['content']}" for n, c in enumerate(chunks, start=1)
    )
    response = client.chat.completions.create(
        model=config.CHAT_DEPLOYMENT,  # your deployment name, not the model name
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Sources:\n{sources}\n\nQuestion: {question}"},
        ],
    )
    return response.choices[0].message.content, response.usage.total_tokens


def main() -> None:
    question = " ".join(sys.argv[1:]).strip() or input("Question: ").strip()
    client = config.openai_client()

    chunks = retrieve(question, client)
    print("\nRetrieved chunks (what the model will read):")
    for n, c in enumerate(chunks, start=1):
        print(f"  [{n}] score={c['@search.score']:.4f}  {c['source']} -> {c['section']}")

    text, tokens = answer(question, chunks, client)
    print(f"\nAnswer:\n{text}")
    print(f"\nSources: {', '.join(sorted({c['source'] for c in chunks}))}")
    print(f"Tokens used: {tokens}")


if __name__ == "__main__":
    main()
