FROM python:3.11-slim-bookworm AS dependencies
WORKDIR /ui
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10002 viewer
COPY requirements.txt .
RUN python -m pip install --no-cache-dir pip==26.2 setuptools==84.1.0 \
    && python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
RUN python -m pip uninstall -y pip

FROM public.ecr.aws/amazonlinux/amazonlinux:2023-minimal@sha256:115cd96018a95d1e173735e9f947986b0fe2bd6015e4e3f6e9dea9130f303c65
RUN microdnf upgrade -y && microdnf install -y python3.11 libgomp ca-certificates shadow-utils \
    && microdnf clean all && ln -s /usr/bin/python3.11 /usr/local/bin/python
COPY --from=dependencies /usr/local/lib/python3.11/site-packages/ /usr/lib/python3.11/site-packages/
RUN useradd --create-home --uid 10002 viewer
WORKDIR /ui
COPY app.py .
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_FILE_WATCHER_TYPE=none STREAMLIT_CLIENT_SHOW_ERROR_DETAILS=none \
    PYTHONDONTWRITEBYTECODE=1 AUTH_MODE=apikey
USER 10002
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=3)"
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
