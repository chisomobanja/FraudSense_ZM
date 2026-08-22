#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

export ML_MODELS_PATH="${ML_MODELS_PATH:-$REPO_DIR/trained_models}"

cd "$SCRIPT_DIR"
exec .venv/bin/python -u -m uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8001}" \
  --proxy-headers \
  --forwarded-allow-ips "${TRUSTED_PROXY_IPS:-*}"
