"""Runs before every test: fake settings so config.py loads without a real .env or Azure."""
import os

os.environ.update({
    "AZURE_OPENAI_ENDPOINT": "https://test.openai.azure.com/",
    "AZURE_OPENAI_API_KEY": "test-key",
    "CHAT_DEPLOYMENT": "gpt-5-mini",
    "EMBEDDING_DEPLOYMENT": "text-embedding-3-small",
    "SEARCH_ENDPOINT": "https://test.search.windows.net",
    "SEARCH_ADMIN_KEY": "test-key",
})
