FROM python:3.11-slim-bookworm

# Patch OS-level CVEs, then install system deps required by torch and native packages
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends \
    gcc g++ libgomp1 \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 trustrag
WORKDIR /app

# Copy requirements first so pip install is a cached layer.
# Re-runs only when requirements.txt changes, not on every code change.
COPY requirements-prod.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.14.1
RUN pip install --no-cache-dir --prefer-binary -r requirements-prod.txt

# Copy only the app package — everything else (evals/, ui/, DATA/, DOCS/) stays out
COPY app/ ./app/
RUN mkdir -p /app/state && chown trustrag:trustrag /app/state
ENV AUTH_MODE=apikey SQLITE_DB_PATH=/app/state/checkpoints.db FEEDBACK_DB_PATH=/app/state/feedback.db
USER trustrag
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=4)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
