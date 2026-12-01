#!/usr/bin/env bash
# Start the gateway on Linux/macOS: Gunicorn + Uvicorn workers, SQLite file.
set -euo pipefail
cd "$(dirname "$0")/.."
export BIND="${BIND:-127.0.0.1:8000}" WEB_CONCURRENCY="${WEB_CONCURRENCY:-2}"
exec python3 -m gunicorn -c gunicorn.conf.py app.main:app
