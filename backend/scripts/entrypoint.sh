#!/bin/bash
set -e

echo "==> Running Alembic migrations..."
alembic upgrade head

if [ "${RUN_DB_BOOTSTRAP:-true}" = "true" ]; then
  echo "==> Bootstrapping database..."
  python scripts/seed_data.py
else
  echo "==> Skipping database bootstrap (RUN_DB_BOOTSTRAP=${RUN_DB_BOOTSTRAP})"
fi

if [ "${RUN_TECHNIQUE_SEED_ON_STARTUP:-true}" = "true" ]; then
  echo "==> Seeding fraud technique registry..."
  python scripts/seed_techniques.py
else
  echo "==> Skipping fraud technique registry seed (RUN_TECHNIQUE_SEED_ON_STARTUP=${RUN_TECHNIQUE_SEED_ON_STARTUP})"
fi

if [ "${RUN_DEMO_SEED_ON_STARTUP:-false}" = "true" ]; then
  echo "==> Seeding demo data (entities, screenshots, leads)..."
  python scripts/seed_demo_data.py
else
  echo "==> Skipping demo seed (RUN_DEMO_SEED_ON_STARTUP=${RUN_DEMO_SEED_ON_STARTUP:-false})"
fi

if [ "${RUN_MODEL_TRAINING_ON_STARTUP:-false}" = "true" ]; then
  echo "==> Training ML models (if not cached)..."
  python scripts/train_models.py
else
  echo "==> Skipping model training on startup (RUN_MODEL_TRAINING_ON_STARTUP=${RUN_MODEL_TRAINING_ON_STARTUP:-false})"
fi

echo "==> Starting FraudSense API..."
if [ "${UVICORN_WORKERS:-1}" = "1" ]; then
  exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --loop asyncio --proxy-headers --forwarded-allow-ips="${TRUSTED_PROXY_IPS:-*}"
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers "${UVICORN_WORKERS}" --loop asyncio --proxy-headers --forwarded-allow-ips="${TRUSTED_PROXY_IPS:-*}"
