# Finma Task Runner
set shell := ["bash", "-uc"]

# Show available recipes
default:
    @just --list

# Start development servers (FastAPI on 8000 and Fava on 5000)
dev:
    uv sync --extra dev
    uv run bean-check ledger/main.beancount
    @echo "Starting Finma API on port 8000 and Fava on port 5000..."
    trap 'kill 0' EXIT; \
    uv run uvicorn finma.api:app --host 0.0.0.0 --port 8000 --reload & \
    uv run fava --host 0.0.0.0 --port 5000 ledger/main.beancount

# Run linting, formatting, and ledger validation checks
check:
    uv run ruff check .
    uv run ruff format --check .
    uv run bean-check ledger/main.beancount

# Format code with Ruff
fmt:
    uv run ruff format .
    uv run ruff check --fix .

# Run unit tests
test:
    uv run --extra dev pytest -v

# Run verification and create release tag
release version:
    @echo "Verifying codebase before release {{version}}..."
    uv run ruff check .
    uv run ruff format --check .
    uv run --extra dev pytest -v
    uv run bean-check ledger/main.beancount
    @echo "Creating git tag {{version}}..."
    git tag {{version}}
    @echo "Tag {{version}} created successfully. Push with: git push origin {{version}}"

# Build local container image
build:
    docker build -t ghcr.io/bfeitknecht/finma:latest .
