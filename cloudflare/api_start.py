"""Cloudflare-only launch guard. The regular Docker and Compose entrypoints are unchanged."""

import json
import os
import tempfile
from hashlib import sha256
from urllib.parse import urlsplit

from psycopg.conninfo import conninfo_to_dict


def prepare(environment):
    """Reject local persistence, insecure transport and missing grants before importing the app."""
    required = (
        "API_KEYS",
        "DOCUMENT_POLICY_JSON",
        "GROQ_API_KEY",
        "QDRANT_CLUSTER_ENDPOINT",
        "QDRANT_API_KEY",
        "QDRANT_COLLECTION",
        "CHAT_DATABASE_URL",
        "DATABASE_URL",
    )
    if any(not environment.get(k, "").strip() for k in required):
        raise ValueError("Missing runtime configuration")
    endpoint = urlsplit(environment["QDRANT_CLUSTER_ENDPOINT"])
    if (
        endpoint.scheme != "https"
        or not endpoint.hostname
        or endpoint.username is not None
        or endpoint.password is not None
        or endpoint.query
        or endpoint.fragment
    ):
        raise ValueError("Expected authenticated remote Qdrant over HTTPS")
    for key in ("CHAT_DATABASE_URL", "DATABASE_URL"):
        dsn = conninfo_to_dict(environment[key])
        if not all(dsn.get(field) for field in ("host", "dbname", "user", "password")):
            raise ValueError("PostgreSQL requires a remote database and credentials")
        if (
            dsn.get("sslmode") != "verify-full"
            or dsn["host"].startswith("/")
            or "sslrootcert" in dsn
        ):
            raise ValueError(
                "PostgreSQL requires hostname verification and the system CA bundle"
            )
    if environment.get("GUARD_MODE", "single_call") not in {"single_call", "nemo", "combined"}:
        raise ValueError("Unsupported guard mode")
    policy = json.loads(environment.pop("DOCUMENT_POLICY_JSON"))
    keys = [k.strip() for k in environment["API_KEYS"].split(",")]
    if not all(len(k) >= 32 for k in keys):
        raise ValueError("Use independent high entropy keys")
    if {sha256(k.encode()).hexdigest() for k in keys} != set(policy["keys"]):
        raise ValueError("Grant fingerprints must match API keys")
    # The application's DocumentPolicy loader also validates subjects and exact source names.
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf8", delete=False, prefix="trustrag-policy-"
    ) as f:
        json.dump(policy, f)
    environment.update(
        AUTH_MODE="apikey",
        DOCUMENT_ACCESS_MODE="restricted",
        DOCUMENT_POLICY_FILE=f.name,
        PGSSLROOTCERT="/etc/pki/tls/cert.pem",
        EMBEDDING_BACKEND="local",
        HYBRID_SEARCH="true",
        GUARD_MODE=environment.get("GUARD_MODE", "single_call"),
        CORS_ORIGINS="",
        ENABLE_EVAL_TRACE="false",
        ENABLE_GRAPH_PREVIEW="false",
        LANGSMITH_TRACING="false",
        LOGFIRE_SEND_TO_LOGFIRE="false",
    )


if __name__ == "__main__":
    try:
        prepare(os.environ)
    except Exception:
        raise SystemExit(
            "Invalid Cloudflare runtime configuration. Check secrets, grants and TLS."
        ) from None
    os.execvp(
        "python",
        [
            "python",
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8080",
            "--no-proxy-headers",
            "--no-access-log",
            "--timeout-graceful-shutdown",
            "45",
        ],
    )
