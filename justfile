# The commands for this repository.

# List the recipes
default:
    @just --list

# Run the API and Fava on 127.0.0.1:8080 with reload. Uses data/ (gitignored), a copy of example/ at first.
[arg("port", long)]
serve port="8080":
    #!/usr/bin/env bash
    set -euo pipefail
    [[ -e data/ledger/main.beancount ]] || { mkdir -p data; cp -r example data/ledger; }
    export FINMA_API_TOKEN="${FINMA_API_TOKEN:-dev}"
    echo "Fava: http://127.0.0.1:{{ port }}/  API: http://127.0.0.1:{{ port }}/api/docs (token: ${FINMA_API_TOKEN})"
    exec uv run finma serve --ledger data/ledger/main.beancount --port "{{ port }}" --reload

# Format every file (treefmt.toml). `just fmt --check` only reports (CI uses it).
fmt *flags:
    treefmt {{ if flags == "--check" { "--ci" } else { flags } }}

# Lint (ruff) and type check (ty)
lint:
    uv sync --locked --quiet
    ruff check .
    ty check

# Run the tests and check the example ledger
test *flags:
    uv run --locked pytest {{ flags }}
    uv run --locked bean-check example/main.beancount

# Everything CI runs: format check, lint, tests.
check:
    just fmt --check
    just lint
    just test

# Build the image for the local architecture (smoke test before a release).
image:
    docker buildx build --load -t finma:dev .

# Run the image from `just image` on :8080 with a copy of the example ledger.
run:
    #!/usr/bin/env bash
    set -euo pipefail
    tmp="$(mktemp -d)"
    cp -r example "${tmp}/ledger"
    chmod -R a+rwX "${tmp}"
    echo "http://127.0.0.1:8080/ (API token: dev)"
    docker run --rm -p 127.0.0.1:8080:8080 -e FINMA_API_TOKEN=dev -v "${tmp}:/data" finma:dev

# Tag vX.Y.Z from pyproject.toml and push (CI publishes the image). --check only validates.
release *flags:
    #!/usr/bin/env bash
    set -euo pipefail
    version="$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml | head -1)"
    tag="v${version}"
    [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "release: pyproject.toml version '$version' is not X.Y.Z" >&2; exit 1; }
    ! git rev-parse -q --verify "refs/tags/$tag" >/dev/null || { echo "release: tag $tag exists; bump pyproject.toml" >&2; exit 1; }
    [[ -z "$(git status --porcelain)" ]] || { echo "release: working tree is not clean; commit first" >&2; exit 1; }
    git fetch -q origin
    [[ "$(git rev-parse HEAD)" == "$(git rev-parse @{u})" ]] || { echo "release: HEAD differs from upstream; push or pull first" >&2; exit 1; }
    just check
    if [[ "{{ flags }}" == *--check* ]]; then echo "$tag is ready"; exit 0; fi
    git tag -a "$tag" -m "Release $version"
    git push origin "$tag"
    echo "release: pushed $tag; CI publishes ghcr.io/bfeitknecht/finma"
