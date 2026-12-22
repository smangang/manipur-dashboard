# Build context is the repository root, so that source_registry.yaml is included.
FROM python:3.12-slim
RUN pip install --no-cache-dir uv
WORKDIR /srv/backend
ENV UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-cache
COPY source_registry.yaml /srv/source_registry.yaml
COPY backend/ ./
RUN useradd --system portal && mkdir -p /data/raw && chown -R portal /data
USER portal
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
