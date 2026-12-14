FROM python:3.11-slim-bookworm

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
# The installer vendors its own libraries. Neither pip nor compilers serve requests.
RUN python -m pip uninstall -y pip \
    && apt-get update && apt-get purge --auto-remove -y gcc g++ \
    && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

# Copy only the app package — everything else (evals/, ui/, DATA/, DOCS/) stays out
COPY app/ ./app/
RUN mkdir -p /app/state/index /app/state/cache && chown -R trustrag:trustrag /app/state
ENV AUTH_MODE=apikey SQLITE_DB_PATH=/app/state/checkpoints.db FEEDBACK_DB_PATH=/app/state/feedback.db \
    QDRANT_CLUSTER_ENDPOINT=/app/state/index PROCESSED_DATA_DIR=/app/state/processed \
    HF_HOME=/app/state/cache/huggingface FLASHRANK_CACHE_DIR=/app/state/cache/ranker \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 \
    LOGFIRE_SEND_TO_LOGFIRE=false LANGSMITH_TRACING=false
USER trustrag
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=4)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--no-proxy-headers", "--timeout-graceful-shutdown", "45"]
