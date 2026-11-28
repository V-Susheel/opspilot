"""Shared settings and helpers. Reads everything from .env so no secret lives in code."""
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # looks for .env in this folder, then parent folders


def require(name: str) -> str:
    """Return a setting from .env, or stop with a clear message if it is missing."""
    value = os.getenv(name, "").strip()
    if not value or value.startswith("<"):
        raise SystemExit(f"Missing setting {name} in .env (see .env.example)")
    return value


AZURE_OPENAI_ENDPOINT = require("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_API_KEY = require("AZURE_OPENAI_API_KEY")
CHAT_DEPLOYMENT = require("CHAT_DEPLOYMENT")
EMBEDDING_DEPLOYMENT = require("EMBEDDING_DEPLOYMENT")

SEARCH_ENDPOINT = require("SEARCH_ENDPOINT")
SEARCH_ADMIN_KEY = require("SEARCH_ADMIN_KEY")
SEARCH_INDEX = os.getenv("SEARCH_INDEX", "runbooks")

EMBEDDING_DIMENSIONS = 1536  # text-embedding-3-small returns 1,536 numbers per text
TOP_K = 3                    # how many chunks to send to the chat model


def openai_client() -> OpenAI:
    """Azure OpenAI 'v1' API: the standard OpenAI SDK pointed at your Foundry resource."""
    base_url = AZURE_OPENAI_ENDPOINT.rstrip("/") + "/openai/v1/"
    return OpenAI(base_url=base_url, api_key=AZURE_OPENAI_API_KEY)


def embed(client: OpenAI, texts: list[str]) -> list[list[float]]:
    """Turn a list of texts into a list of vectors (one vector per text)."""
    response = client.embeddings.create(model=EMBEDDING_DEPLOYMENT, input=texts)
    return [item.embedding for item in response.data]
