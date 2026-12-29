# finma image: one uvicorn process serves the API (/api) and Fava (every other
# path) on port 8080. The PVC at /data holds the ledger. This image does not
# contain a ledger: run `finma init /data/ledger` once on a new volume.
# Beancount has manylinux wheels only, so the base is Debian slim, not Alpine.
FROM python:3.14-slim-trixie
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /usr/local/bin/uv

# uv uses the base image Python only. It never downloads one.
# No cache: build runs as root, runtime as 1000. A shared cache dir breaks.
ENV UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=/usr/local/bin/python3 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project
COPY README.md ./
COPY src ./src
# /app stays root-owned: the runtime user (1000) reads it and writes only to
# /data, so a compromised process cannot rewrite its own code.
RUN uv sync --frozen --no-dev
# The publish workflow passes the Git tag.
ARG VERSION=dev
ENV FINMA_VERSION=${VERSION} \
    FINMA_LEDGER=/data/ledger/main.beancount \
    PATH=/app/.venv/bin:$PATH
USER 1000:1000
EXPOSE 8080
ENTRYPOINT ["finma", "serve", "--host", "0.0.0.0", "--port", "8080"]
