FROM python:3.11-slim-bookworm
WORKDIR /ui
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10002 viewer
COPY requirements.txt .
RUN python -m pip install --no-cache-dir pip==26.2 setuptools==84.1.0 \
    && python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
RUN python -m pip uninstall -y pip
COPY app.py .
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_FILE_WATCHER_TYPE=none STREAMLIT_CLIENT_SHOW_ERROR_DETAILS=none \
    PYTHONDONTWRITEBYTECODE=1 AUTH_MODE=apikey
USER 10002
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=3)"
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
