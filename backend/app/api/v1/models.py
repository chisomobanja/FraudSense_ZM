from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any
from app.database import get_db, AsyncSessionLocal
from app.models.user import User
from app.ml.model_manager import model_manager
from app.core.auth import require_admin, get_current_user
from app.services.community_intelligence import export_reports_for_training
from app.config import settings
import json, os

router = APIRouter(prefix="/models", tags=["ML Models"])

COMMUNITY_INTEL_PATH = os.path.join(settings.ML_MODELS_PATH, "community_intel.json")


@router.get("/performance", response_model=Dict[str, Any])
async def get_model_performance(
    current_user: User = Depends(require_admin()),
):
    return model_manager.get_performance()


async def _retrain_task():
    import subprocess, sys
    import structlog
    logger = structlog.get_logger()
    logger.info("model_retrain_started")
    try:
        # Export verified community reports so the training script can use them.
        async with AsyncSessionLocal() as db:
            reports = await export_reports_for_training(db)

        os.makedirs(os.path.dirname(COMMUNITY_INTEL_PATH), exist_ok=True)
        with open(COMMUNITY_INTEL_PATH, "w") as f:
            json.dump(reports, f)
        logger.info("community_intel_exported", report_count=len(reports))

        result = subprocess.run(
            [sys.executable, "/app/scripts/train_models.py", "--force"],
            capture_output=True, text=True, timeout=600,
        )
        if result.returncode != 0:
            logger.error("model_retrain_failed", stderr=result.stderr[-2000:])
        else:
            logger.info("model_retrain_complete")
        model_manager.load_all()
    except Exception as e:
        logger.error("model_retrain_failed", error=str(e))


@router.post("/retrain", status_code=status.HTTP_202_ACCEPTED)
async def trigger_retrain(
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin()),
):
    background_tasks.add_task(_retrain_task)
    return {"message": "Model retraining started in background", "status": "accepted"}


@router.get("/feature-importance", response_model=Dict[str, float])
async def feature_importance(
    current_user: User = Depends(require_admin()),
):
    from app.ml.fraud_classifier import fraud_classifier
    importance = fraud_classifier.get_feature_importance()
    if not importance:
        raise HTTPException(status_code=503, detail="Fraud classifier not loaded")
    return importance
