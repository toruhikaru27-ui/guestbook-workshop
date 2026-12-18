FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM python:3.12.14-slim

WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-install-project

ARG APP_VERSION=0.2.0
ENV APP_VERSION=${APP_VERSION}

COPY --chmod=0644 main.py config.py observability.py logging.json ./
USER 10001:10001
CMD ["/app/.venv/bin/uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--log-config", "logging.json"]
