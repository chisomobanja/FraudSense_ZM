#!/bin/bash
cd /home/chisomobanja/FraudSense_ZM/backend
export ML_MODELS_PATH=/tmp/opencode/ml_models
exec .venv/bin/python -u -m uvicorn app.main:app --host 0.0.0.0 --port 8001
