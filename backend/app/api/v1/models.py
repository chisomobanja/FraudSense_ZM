from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any
from datetime import datetime, timezone
from app.database import get_db, AsyncSessionLocal
from app.models.user import User
from app.ml.model_manager import model_manager
from app.ml.drift_detector import drift_detector
from app.ml.ab_testing import ab_testing
from app.ml.model_versioning import (
    snapshot_current_models,
    restore_from_snapshot,
    list_versions,
    generate_gitattributes,
)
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
        snapshot_current_models()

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


@router.get("/history")
async def get_model_history(
    current_user: User = Depends(require_admin()),
):
    return list_versions()


@router.post("/rollback/{version_tag}")
async def rollback_model(
    version_tag: str,
    current_user: User = Depends(require_admin()),
):
    history_path = os.path.join(settings.ML_MODELS_PATH, "history.json")
    if not os.path.exists(history_path):
        raise HTTPException(status_code=404, detail="No history found")

    with open(history_path) as f:
        history = json.load(f)

    target = next((h for h in history if h["version"] == version_tag), None)
    if not target:
        # Try restoring from snapshot directly
        success = restore_from_snapshot(version_tag)
        if not success:
            raise HTTPException(status_code=404, detail="Version not found in history or snapshots")
    else:
        metrics_path = os.path.join(settings.ML_MODELS_PATH, "metrics.json")
        with open(metrics_path) as f:
            metrics = json.load(f)
        metrics["manifest"] = target["manifest"]
        metrics["version_tag"] = target["version"]
        metrics["last_updated"] = datetime.now(timezone.utc).isoformat()
        with open(metrics_path, "w") as f:
            json.dump(metrics, f, indent=2)

        restore_from_snapshot(version_tag)

    model_manager.load_all()
    return {"message": f"Rolled back to version {version_tag}", "status": "success"}


@router.get("/feature-importance", response_model=Dict[str, float])
async def feature_importance(
    current_user: User = Depends(require_admin()),
):
    from app.ml.fraud_classifier import fraud_classifier
    importance = fraud_classifier.get_feature_importance()
    if not importance:
        raise HTTPException(status_code=503, detail="Fraud classifier not loaded")
    return importance


# ── Data Drift Detection Endpoints ─────────────────────────────────────────────

@router.get("/drift/status")
async def get_drift_status(
    current_user: User = Depends(require_admin()),
):
    report = drift_detector.get_latest_report()
    return {
        "is_ready": drift_detector.is_ready(),
        "latest_report": report,
    }


@router.post("/drift/check")
async def check_drift(
    current_user: User = Depends(require_admin()),
):
    from app.database import AsyncSessionLocal
    from sqlalchemy import select, func
    from app.models.training import TrainingSample

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(TrainingSample).order_by(TrainingSample.created_at.desc()).limit(500)
        )
        samples = result.scalars().all()

    if not samples:
        raise HTTPException(status_code=400, detail="No training samples available for drift check")

    transactions = [
        {
            "amount": s.amount,
            "currency": s.currency,
            "sender_account": s.sender_account,
            "receiver_account": s.receiver_account,
            "provider": s.provider,
            "payment_method": s.payment_method,
            "merchant_category": s.merchant_category,
            "is_vpn": s.is_vpn,
            "is_proxy": s.is_proxy,
        }
        for s in samples
    ]
    labels = [1 if s.is_fraud else 0 for s in samples]

    result = drift_detector.detect_from_transactions(transactions, labels)
    drift_detector.save_report(result)

    return {
        "is_drifting": result.is_drifting,
        "drift_score": result.drift_score,
        "drifted_features": result.drifted_features,
        "fraud_rate_drift": result.fraud_rate_drift,
        "recommendation": result.recommendation,
        "psi_values": result.psi_values,
    }


# ── A/B Testing Endpoints ──────────────────────────────────────────────────────

@router.get("/ab-testing/status")
async def get_ab_testing_status(
    current_user: User = Depends(require_admin()),
):
    return {
        "is_enabled": ab_testing.is_enabled(),
        "control_version": ab_testing.get_control_version(),
        "challenger_version": ab_testing.get_challenger_version(),
        "performance": ab_testing.get_performance_summary(),
    }


@router.post("/ab-testing/set-challenger")
async def set_ab_test_challenger(
    version_tag: str,
    current_user: User = Depends(require_admin()),
):
    history_path = os.path.join(settings.ML_MODELS_PATH, "history.json")
    if not os.path.exists(history_path):
        raise HTTPException(status_code=404, detail="No model history found")

    with open(history_path) as f:
        history = json.load(f)

    target = next((h for h in history if h["version"] == version_tag), None)
    if not target:
        raise HTTPException(status_code=404, detail=f"Version {version_tag} not found in history")

    manifest = target.get("manifest", {})
    metrics = {"accuracy": target.get("accuracy", 0)}

    ab_testing.set_challenger(version_tag, manifest, metrics)
    return {
        "message": f"Challenger set to version {version_tag}",
        "config": {
            "challenger_traffic_pct": ab_testing.config.rules.get("challenger_traffic_pct", 10) if ab_testing.config else 10,
        },
    }


@router.post("/ab-testing/evaluate")
async def evaluate_ab_test(
    current_user: User = Depends(require_admin()),
):
    result = ab_testing.evaluate_and_promote()
    return {
        "result": result,
        "performance": ab_testing.get_performance_summary(),
    }


# ── Version Management Endpoints ───────────────────────────────────────────────

@router.get("/versions")
async def list_model_versions(
    current_user: User = Depends(require_admin()),
):
    return list_versions()


@router.get("/gitattributes")
async def get_gitattributes(
    current_user: User = Depends(require_admin()),
):
    return {
        "gitattributes": generate_gitattributes(),
        "instructions": "Save this content to .gitattributes in the repo root and run: git lfs track, git add .gitattributes, git commit",
    }
