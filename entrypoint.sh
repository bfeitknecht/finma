#!/bin/sh
set -e

# Default data directory initialization
DATA_DIR="${DATA_DIR:-/data}"
LEDGER_DIR="$DATA_DIR/ledger"
DOCS_DIR="$DATA_DIR/documents"

mkdir -p "$LEDGER_DIR" "$DOCS_DIR"

# If ledger does not exist in PVC, seed it from /app/ledger
if [ ! -f "$LEDGER_DIR/main.beancount" ]; then
    echo "Initializing ledger data into $LEDGER_DIR..."
    cp -rn /app/ledger/* "$LEDGER_DIR/" 2>/dev/null || true
fi

echo "Starting Nginx reverse proxy..."
nginx

echo "Starting Finma Core API (Uvicorn on port 8000)..."
FINMA_LEDGER_PATH="$LEDGER_DIR/main.beancount" \
FINMA_INBOX_PATH="$LEDGER_DIR/inbox.beancount" \
python3 -m uvicorn finma.api:app --host 127.0.0.1 --port 8000 &

echo "Starting Fava (port 5000)..."
exec fava --host 127.0.0.1 --port 5000 "$LEDGER_DIR/main.beancount"
