"""Export the FastAPI contract offline from a checkout with backend dependencies."""

import json
import os
from pathlib import Path
import sys

frontend = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(frontend.parent))
os.environ.update(
    PYTHON_DOTENV_DISABLED="1",
    QDRANT_CLUSTER_ENDPOINT=":memory:",
    EMBEDDING_BACKEND="local",
    HF_HUB_OFFLINE="1",
    LOGFIRE_SEND_TO_LOGFIRE="false",
    LANGSMITH_TRACING="false",
    AUTH_MODE="apikey",
    API_KEYS="",
    GROQ_API_KEY="offline-placeholder",
    DOCUMENT_ACCESS_MODE="shared",
    DOCUMENT_POLICY_FILE="",
    CHAT_DATABASE_URL="",
    DATABASE_URL="",
)

from app.main import app

content = json.dumps(app.openapi(), indent=2) + "\n"
snapshot = frontend / "openapi.json"
if "--check" in sys.argv:
    if snapshot.read_text(encoding="utf-8") != content:
        raise SystemExit("OpenAPI snapshot has changed. Review and regenerate the frontend types.")
else:
    snapshot.write_text(content, encoding="utf-8", newline="\n")
