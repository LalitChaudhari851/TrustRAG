FROM python:3.11-slim-bookworm AS dependencies

# Patch OS-level CVEs, then install system deps required by torch and native packages
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends \
    gcc g++ libgomp1 \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 trustrag
WORKDIR /app

# Copy requirements first so pip install is a cached layer.
# The image includes the in-process LiteLLM SDK from the production requirements.
RUN python -m pip install --no-cache-dir pip==26.2 setuptools==84.1.0
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.14.1
COPY requirements-prod.txt .
RUN pip install --no-cache-dir --prefer-binary -r requirements-prod.txt
RUN python -m pip check
# Only the CPython 3.11 packages cross into the runtime image.
RUN python -m pip uninstall -y pip

FROM public.ecr.aws/amazonlinux/amazonlinux:2023-minimal@sha256:115cd96018a95d1e173735e9f947986b0fe2bd6015e4e3f6e9dea9130f303c65
RUN microdnf upgrade -y && microdnf install -y python3.11 libgomp ca-certificates shadow-utils \
    && microdnf clean all && ln -s /usr/bin/python3.11 /usr/local/bin/python
COPY --from=dependencies /usr/local/lib/python3.11/site-packages/ /usr/lib/python3.11/site-packages/
RUN useradd --create-home --uid 10001 trustrag
WORKDIR /app

# Copy only the app package — everything else (evals/, ui/, DATA/, DOCS/) stays out
COPY app/ ./app/
COPY cloudflare/api_start.py ./cloudflare_start.py
RUN mkdir -p /app/state/index /app/state/cache && chown -R trustrag:trustrag /app/state
ENV AUTH_MODE=apikey SQLITE_DB_PATH=/app/state/checkpoints.db FEEDBACK_DB_PATH=/app/state/feedback.db \
    QDRANT_CLUSTER_ENDPOINT=/app/state/index PROCESSED_DATA_DIR=/app/state/processed \
    HF_HOME=/app/state/cache/huggingface FLASHRANK_CACHE_DIR=/app/state/cache/ranker \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 \
    LOGFIRE_SEND_TO_LOGFIRE=false LANGSMITH_TRACING=false
USER trustrag
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=4)"

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--no-proxy-headers", "--timeout-graceful-shutdown", "45"]
