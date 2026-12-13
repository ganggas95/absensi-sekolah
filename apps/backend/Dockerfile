FROM python:3.12-slim AS base
WORKDIR /app
ENV PYTHONPATH=/app
# Release metadata is injected by the build (see docker-compose.prod.yml).
ARG APP_VERSION=""
ARG GIT_SHA=""
ARG BUILD_DATE=""
ENV APP_VERSION=${APP_VERSION} GIT_SHA=${GIT_SHA} BUILD_DATE=${BUILD_DATE}
LABEL org.opencontainers.image.title="Absensi Siswa SMPI Backend" \
      org.opencontainers.image.description="FastAPI backend untuk absensi dan e-Rapor siswa" \
      org.opencontainers.image.source="https://github.com/ganggas95/absensi-sekolah" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.created="${BUILD_DATE}"
# E2E builds skip the heavy face dependencies and run with FACE_ENGINE=stub.
ARG INSTALL_FACE_DEPS=1
# Set to 0 to download the model from a mounted volume on first start instead.
ARG FACE_MODEL_PREFETCH=1
ENV FACE_MODEL_ROOT=/models
# Albumentations performs an update check on import; skip it at runtime.
ENV NO_ALBUMENTATIONS_UPDATE=1
ENV PIP_DEFAULT_TIMEOUT=120
COPY requirements.txt ./
COPY requirements-face.txt ./
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && pip install --no-cache-dir --retries 5 -r requirements.txt \
    && if [ "$INSTALL_FACE_DEPS" = "1" ]; then \
        pip install --no-cache-dir --retries 5 -r requirements-face.txt; \
    fi \
    && rm -rf /var/lib/apt/lists/*
COPY . .
RUN if [ "$INSTALL_FACE_DEPS" = "1" ] && [ "$FACE_MODEL_PREFETCH" = "1" ]; then \
        python scripts/download_face_models.py; \
    fi

# Jupyter target: same Python/model environment as the API, plus JupyterLab.
# Start it with the "notebook" Compose profile (see docker-compose.yml).
FROM base AS jupyter
ARG JUPYTERLAB_VERSION=4.4.1
RUN pip install --no-cache-dir "jupyterlab==${JUPYTERLAB_VERSION}" -r requirements-notebook.txt
EXPOSE 8888
CMD ["sh", "/app/scripts/run_jupyter.sh"]

# Default target used by the backend service and by docker-compose.e2e.yml.
FROM base AS backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
