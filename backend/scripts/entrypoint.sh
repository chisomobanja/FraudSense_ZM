#!/bin/bash
set -e

echo "==> Running Alembic migrations..."
alembic upgrade head

echo "==> Seeding database..."
python scripts/seed_data.py

echo "==> Seeding fraud technique registry..."
python scripts/seed_techniques.py

echo "==> Seeding demo data (entities, screenshots, leads)..."
python scripts/seed_demo_data.py

echo "==> Training ML models (if not cached)..."
python scripts/train_models.py

echo "==> Starting FraudSense API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2 --loop asyncio
