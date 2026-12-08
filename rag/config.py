"""Shared settings and helpers. Reads everything from .env (laptop) or environment variables (container).

Keys are optional:
- If AZURE_OPENAI_API_KEY / SEARCH_ADMIN_KEY are set (your laptop), they are used.
- If they are empty (AKS), the app signs in with its Entra ID identity instead (workload identity).
"""
import os

from azure.core.credentials import AzureKeyCredential
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # looks for .env in this folder, then parent folders; does nothing if there is none


def require(name: str) -> str:
    """Return a setting, or stop with a clear message if it is missing."""
    value = os.getenv(name, "").strip()
    if not value or value.startswith("<"):
        raise SystemExit(f"Missing setting {name} in .env (see .env.example)")
    return value


def optional(name: str) -> str:
    """Return a setting, or an empty string if it is not set."""
    value = os.getenv(name, "").strip()
    return "" if value.startswith("<") else value


AZURE_OPENAI_ENDPOINT = require("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_API_KEY = optional("AZURE_OPENAI_API_KEY")
CHAT_DEPLOYMENT = require("CHAT_DEPLOYMENT")
EMBEDDING_DEPLOYMENT = require("EMBEDDING_DEPLOYMENT")

SEARCH_ENDPOINT = require("SEARCH_ENDPOINT")
SEARCH_ADMIN_KEY = optional("SEARCH_ADMIN_KEY")
SEARCH_INDEX = os.getenv("SEARCH_INDEX", "runbooks")

EMBEDDING_DIMENSIONS = 1536  # text-embedding-3-small returns 1,536 numbers per text
TOP_K = 3                    # how many chunks to send to the chat model

_credential = None


def azure_credential():
    """One shared Entra ID credential. On AKS it uses workload identity; on a laptop, your az login."""
    global _credential
    if _credential is None:
        if os.getenv("OPSPILOT_AUTH") == "cli":
            # In GitHub Actions: use the identity that azure/login signed in with, nothing else
            from azure.identity import AzureCliCredential
            _credential = AzureCliCredential()
        else:
            from azure.identity import DefaultAzureCredential
            _credential = DefaultAzureCredential()
    return _credential


def openai_client() -> OpenAI:
    """Azure OpenAI 'v1' API: the standard OpenAI SDK pointed at your Foundry resource."""
    base_url = AZURE_OPENAI_ENDPOINT.rstrip("/") + "/openai/v1/"
    if AZURE_OPENAI_API_KEY:
        return OpenAI(base_url=base_url, api_key=AZURE_OPENAI_API_KEY)
    # No key: fetch a short-lived Entra ID token before each call instead.
    from azure.identity import get_bearer_token_provider
    token_provider = get_bearer_token_provider(azure_credential(), "https://cognitiveservices.azure.com/.default")
    return OpenAI(base_url=base_url, api_key=token_provider)


def search_credential():
    """Admin key if one is set, otherwise the Entra ID identity."""
    return AzureKeyCredential(SEARCH_ADMIN_KEY) if SEARCH_ADMIN_KEY else azure_credential()


def auth_mode() -> str:
    return "keys" if AZURE_OPENAI_API_KEY else "identity (no keys)"


def embed(client: OpenAI, texts: list[str]) -> list[list[float]]:
    """Turn a list of texts into a list of vectors (one vector per text)."""
    response = client.embeddings.create(model=EMBEDDING_DEPLOYMENT, input=texts)
    return [item.embedding for item in response.data]
