# The commands for this repository.

# List the recipes
default:
    @just --list

# Serve the application locally (API on :8000, Fava on :5000)
serve port="5000" api_port="8000":
    #!/usr/bin/env sh
    set -eu
    uv sync --extra dev
    uv run bean-check ledger/main.beancount
    echo "==> Starting Finma API on :{{ api_port }} and Fava on :{{ port }}"
    trap 'kill 0' EXIT
    uv run uvicorn finma.api:app --host 0.0.0.0 --port "{{ api_port }}" --reload &
    uv run fava --host 0.0.0.0 --port "{{ port }}" ledger/main.beancount

# Check the repository (linting, formatting, ledger validation)
check *flags:
    #!/usr/bin/env sh
    set -eu
    uv run ruff check .
    uv run ruff format --check .
    uv run bean-check ledger/main.beancount

# Format code with Ruff
fmt *flags:
    uv run ruff format .
    uv run ruff check --fix .

# Run test suite
test *flags:
    uv run --extra dev pytest -v

# Build the container image locally
image:
    docker build -t ghcr.io/bfeitknecht/finma:dev .

# Run the image built by `just image`
run:
    docker rm -f finma-preview >/dev/null 2>&1 || true
    docker run -d --rm --name finma-preview -p 8080:80 ghcr.io/bfeitknecht/finma:dev
    @echo "→ http://localhost:8080"

# Tag `v<VERSION>` and push. `--check` validates only. The tag starts the image build.
release *flags:
    #!/usr/bin/env sh
    # The recipe never commits. It tags a clean tree that matches origin.
    set -eu
    version="$(tr -d '[:space:]' < VERSION)"
    tag="v${version}"
    printf '%s' "${version}" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' \
        || { echo "release: VERSION '${version}' is not X.Y.Z" >&2; exit 1; }
    ! git rev-parse -q --verify "refs/tags/${tag}" >/dev/null \
        || { echo "release: tag ${tag} exists; bump VERSION" >&2; exit 1; }
    [ -z "$(git status --porcelain)" ] || { echo "release: working tree is not clean; commit first" >&2; exit 1; }
    git fetch -q origin
    [ "$(git rev-parse HEAD)" = "$(git rev-parse '@{u}')" ] \
        || { echo "release: HEAD differs from upstream; push or pull first" >&2; exit 1; }
    just check
    just test
    case "{{ flags }}" in *--check*) echo "${tag} is ready"; exit 0 ;; esac
    git tag -a "${tag}" -m "Release ${version}"
    git push origin "${tag}"
    echo "release: pushed ${tag}; CI publishes ghcr.io/bfeitknecht/finma"
