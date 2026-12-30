# The API and the worker: one image, two commands (see infra/docker-compose.yml).
FROM python:3.12-slim

# uv installs the locked dependencies, and runs env-script tools' uv projects.
COPY --from=ghcr.io/astral-sh/uv:0.14 /uv /uvx /bin/

WORKDIR /app

# The locked dependencies first, so this layer is cached between code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra postgres --extra s3 --no-install-project
ENV PATH="/app/.venv/bin:${PATH}"

COPY . .

# Run as a user, not root.
RUN useradd --create-home --uid 1000 runner && mkdir -p /data/storage \
    && chown -R runner /app /data
USER runner

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
