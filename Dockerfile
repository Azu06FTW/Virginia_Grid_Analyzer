# The daily job: loads new files into Snowflake, then builds and tests the tables with dbt.
# Settings and the Snowflake key are given when it runs. They are never stored in the image.
FROM ghcr.io/astral-sh/uv:0.14.0 AS uv

FROM python:3.12-slim
COPY --from=uv /uv /bin/uv
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy

# Packages first: Docker reuses this slow step until uv.lock changes
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --only-group warehouse --no-cache

COPY warehouse ./warehouse

# Run as an ordinary user, and write only to /tmp
ENV PATH="/app/.venv/bin:$PATH" HOME=/tmp PYTHONDONTWRITEBYTECODE=1 \
    DBT_TARGET_PATH=/tmp/target DBT_LOG_PATH=/tmp/logs
USER 1000
ENTRYPOINT ["python", "warehouse/daily.py"]
