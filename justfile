# The commands for this repository.

# List the commands
default:
    @just --list

# Serve the API and Fava with live reload on http://127.0.0.1:8080. Uses data/ (gitignored), a copy of example/ at first.
[arg("port", long)]
serve port="8080":
    #!/usr/bin/env bash
    set -euo pipefail
    [[ -e data/ledger/main.beancount ]] || { mkdir -p data; cp -r example data/ledger; }
    export FINMA_API_TOKEN="${FINMA_API_TOKEN:-dev}"
    echo "Fava: http://127.0.0.1:{{ port }}/  API: http://127.0.0.1:{{ port }}/api/docs (token: ${FINMA_API_TOKEN})"
    exec uv run finma serve --ledger data/ledger/main.beancount --port "{{ port }}" --reload

# Build the container image. --run: also start it on http://127.0.0.1:8080.
[arg("image", long, value="yes")]
[arg("run", long, value="yes")]
build image="yes" run="":
    #!/usr/bin/env bash
    set -euo pipefail
    docker buildx build --load -t finma:dev .
    if [[ -n "{{ run }}" ]]; then
        tmp="$(mktemp -d)"
        cp -r example "${tmp}/ledger"
        chmod -R a+rwX "${tmp}"
        echo "API token: dev"
        docker run --rm -p 127.0.0.1:8080:8080 -e FINMA_API_TOKEN=dev -v "${tmp}:/data" finma:dev
    fi

# Format every file (treefmt.toml). --check only reports.
[arg("check", long, value="--ci")]
fmt check="":
    treefmt {{ check }}

# Run the tests and check the example ledger
test *flags:
    uv run --locked pytest {{ flags }}
    uv run --locked bean-check example/main.beancount

# Everything CI runs: format, lint, tests
check: (fmt "--ci") _lint test

# Remove build output
clean:
    rm -rf .pytest_cache .ruff_cache

# Tag the next version and push. CI publishes ghcr.io/bfeitknecht/finma. --check only validates. Pre-release: --pre rc
[arg("check", long, value="yes")]
[arg("major", long, value="major")]
[arg("minor", long, value="minor")]
[arg("patch", long, value="patch")]
[arg("pre", long)]
[group("on request")]
release major="" minor="" patch="" pre="" check="":
    #!/usr/bin/env bash
    set -euo pipefail
    # The tags on origin count. '~' sorts a pre-release before its version.
    current="$(git ls-remote --tags --refs origin 'v[0-9]*' | sed 's|.*/v||; s|-|~|' | sort -V | tail -n 1 | tr '~' '-')"
    version="$(just _next "${current:-0.0.0}" "{{ major + minor + patch }}" {{ quote(pre) }})"
    tag="v${version}"
    stop() { echo "release: $1" >&2; exit 1; }
    git fetch -q origin
    head="$(git rev-parse HEAD)"
    [[ -z "$(git status --porcelain)" ]] || stop "the working tree is not clean; commit first"
    [[ "${head}" == "$(git rev-parse origin/main)" ]] || stop "HEAD differs from origin/main; push or pull first"
    just check
    [[ -z "$(git status --porcelain)" && "${head}" == "$(git rev-parse HEAD)" ]] || stop "the checkout changed during the checks"
    if [[ -n "{{ check }}" ]]; then echo "release: ${tag} is ready"; exit; fi
    git tag -a --cleanup=whitespace "${tag}" "${head}" -m "Release ${version}"
    git push origin "refs/tags/${tag}"
    echo "release: pushed ${tag}; CI publishes ghcr.io/bfeitknecht/finma"

# Lint (ruff) and type check (ty)
_lint:
    uv sync --locked --quiet
    ruff check .
    ty check

# Print the version after `current`. A level ends a pre-release: 0.3.0-rc.1, minor, gives 0.3.0.
[positional-arguments]
_next current level pre="":
    #!/usr/bin/env bash
    set -euo pipefail
    [[ "$1" =~ ^([0-9]+)\.([0-9]+)\.([0-9]+)(-([a-z]+)\.([0-9]+))?$ ]] || { echo "version '$1' is not X.Y.Z or X.Y.Z-name.N" >&2; exit 1; }
    major="${BASH_REMATCH[1]}" minor="${BASH_REMATCH[2]}" patch="${BASH_REMATCH[3]}" name="${BASH_REMATCH[5]}" number="${BASH_REMATCH[6]}"
    [[ "$3" =~ ^[a-z]*$ ]] || { echo "--pre takes a name such as rc, alpha or preview" >&2; exit 1; }
    end=""
    if [[ -n "$name" && -z "$3" ]]; then end=yes; fi
    case "$2" in
        major) if [[ -z "$end" || "$minor.$patch" != 0.0 ]]; then major=$((major + 1)); fi; minor=0 patch=0 ;;
        minor) if [[ -z "$end" || "$patch" != 0 ]]; then minor=$((minor + 1)); fi; patch=0 ;;
        patch) if [[ -z "$end" ]]; then patch=$((patch + 1)); fi ;;
        "") [[ -n "$name" && -n "$3" ]] || { echo "choose one: --major, --minor or --patch" >&2; exit 1; } ;;
        *) echo "choose only one: --major, --minor or --patch" >&2; exit 1 ;;
    esac
    if [[ -z "$3" ]]; then echo "$major.$minor.$patch"
    elif [[ -z "$2" && "$name" == "$3" ]]; then echo "$major.$minor.$patch-$3.$((number + 1))"
    else echo "$major.$minor.$patch-$3.1"; fi
