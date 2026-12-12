"""Shared settings and helpers. Reads everything from .env (laptop) or environment variables (container).

Day 7: OPSPILOT_CLOUD picks the cloud. "azure" (the default) uses Azure OpenAI + Azure AI Search;
"aws" uses Amazon Bedrock + S3 Vectors through aws_backend.py, and the Azure settings are not needed.

Keys are optional (Azure):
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


CLOUD = os.getenv("OPSPILOT_CLOUD", "azure").strip().lower()
if CLOUD not in ("azure", "aws"):
    raise SystemExit(f"OPSPILOT_CLOUD must be 'azure' or 'aws', not '{CLOUD}'")
_azure_setting = require if CLOUD == "azure" else optional  # on AWS the Azure settings may be missing

# ---------- Azure (Days 1-6) ----------
AZURE_OPENAI_ENDPOINT = _azure_setting("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_API_KEY = optional("AZURE_OPENAI_API_KEY")
CHAT_DEPLOYMENT = _azure_setting("CHAT_DEPLOYMENT")
EMBEDDING_DEPLOYMENT = _azure_setting("EMBEDDING_DEPLOYMENT")

SEARCH_ENDPOINT = _azure_setting("SEARCH_ENDPOINT")
SEARCH_ADMIN_KEY = optional("SEARCH_ADMIN_KEY")
SEARCH_INDEX = os.getenv("SEARCH_INDEX", "runbooks")

# ---------- AWS (Day 7) ----------
AWS_REGION = os.getenv("AWS_REGION", "us-east-2")  # Lambda sets AWS_REGION by itself
BEDROCK_CHAT_MODEL = os.getenv("BEDROCK_CHAT_MODEL", "us.amazon.nova-2-lite-v1:0")
BEDROCK_EMBED_MODEL = os.getenv("BEDROCK_EMBED_MODEL", "amazon.titan-embed-text-v2:0")
VECTOR_BUCKET = os.getenv("VECTOR_BUCKET", "")
VECTOR_INDEX = os.getenv("VECTOR_INDEX", "runbooks")

# text-embedding-3-small returns 1,536 numbers per text; Titan Text Embeddings V2 returns 1,024
EMBEDDING_DIMENSIONS = 1536 if CLOUD == "azure" else 1024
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


def openai_client() -> OpenAI | None:
    """Azure OpenAI 'v1' API: the standard OpenAI SDK pointed at your Foundry resource.

    On AWS there is no OpenAI client (Bedrock is called from aws_backend.py), so this returns None.
    """
    if CLOUD == "aws":
        return None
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
    if CLOUD == "aws":
        return "aws iam role (no keys)"
    return "keys" if AZURE_OPENAI_API_KEY else "identity (no keys)"


def embed(client: OpenAI, texts: list[str]) -> list[list[float]]:
    """Turn a list of texts into a list of vectors (one vector per text)."""
    response = client.embeddings.create(model=EMBEDDING_DEPLOYMENT, input=texts)
    return [item.embedding for item in response.data]
