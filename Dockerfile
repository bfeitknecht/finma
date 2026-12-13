FROM python:3.11-slim

# Install system dependencies (nginx, git, curl)
RUN apt-get update && apt-get install -y --no-install-recommends \
    nginx \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv from official binary
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Enable bytecode compilation
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy

# Install Python dependencies using uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy application and initial ledger template
COPY finma/ /app/finma/
COPY ledger/ /app/ledger/
COPY nginx.conf /etc/nginx/nginx.conf
COPY entrypoint.sh /app/entrypoint.sh

RUN chmod +x /app/entrypoint.sh

# Add virtual environment to PATH
ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 80

VOLUME ["/data"]

ENTRYPOINT ["/app/entrypoint.sh"]
