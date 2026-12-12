"""Runs before every test: fake settings so config.py loads without a real .env or Azure."""
import os
import tempfile

os.environ.update({
    "AZURE_OPENAI_ENDPOINT": "https://test.openai.azure.com/",
    "AZURE_OPENAI_API_KEY": "test-key",
    "CHAT_DEPLOYMENT": "gpt-5-mini",
    "EMBEDDING_DEPLOYMENT": "text-embedding-3-small",
    "OPSPILOT_CLOUD": "azure",
    "SEARCH_ENDPOINT": "https://test.search.windows.net",
    "SEARCH_ADMIN_KEY": "test-key",
    "MODEL_DIR": tempfile.mkdtemp(),  # empty: the API starts with ML "off"; tests plug models in
})
