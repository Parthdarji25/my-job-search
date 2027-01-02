# region: two-stages
FROM ghcr.io/astral-sh/uv:0.13.6-python3.13-trixie-slim AS build
WORKDIR /srv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

FROM python:3.13-slim-trixie
WORKDIR /srv
ENV PATH=/srv/.venv/bin:$PATH PYTHONUNBUFFERED=1 ENV=production HOST=0.0.0.0 PORT=8100
COPY --from=build /srv/.venv .venv
# endregion: two-stages
COPY alembic.ini ./
COPY migrations migrations
COPY app app
# The running app may not write here, so without this Python would compile every file again at each start.
RUN python -m compileall -q app migrations
USER 10001
EXPOSE 8100
CMD ["python", "-m", "app"]
