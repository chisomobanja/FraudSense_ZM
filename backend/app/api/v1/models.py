from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any, List, Optional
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
from pathlib import Path
import json, os, sys, subprocess, tempfile

router = APIRouter(prefix="/models", tags=["ML Models"])

COMMUNITY_INTEL_PATH = os.path.join(settings.ML_MODELS_PATH, "community_intel.json")
REPO_ROOT = Path(__file__).resolve().parents[4]
EVALUATION_SCRIPT_PATH = REPO_ROOT / "backend" / "scripts" / "evaluate_model_bundle.py"
TRAINING_SCRIPT_PATH = REPO_ROOT / "backend" / "scripts" / "train_models.py"


def _discover_model_bundles() -> list[dict[str, Any]]:
    candidates = [
        REPO_ROOT / "trained_models",
        *sorted(REPO_ROOT.glob("trained_models_backup_*")),
        *sorted(REPO_ROOT.glob("fraudsense_*models*")),
    ]
    bundles: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path in candidates:
        metrics_path = path / "metrics.json"
        if not path.is_dir() or not metrics_path.exists():
            continue
        resolved = str(path.resolve())
        if resolved in seen:
            continue
        seen.add(resolved)
        try:
            metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        except Exception:
            metrics = {}
        bundles.append({
            "name": path.name,
            "path": resolved,
            "version_tag": metrics.get("version_tag"),
            "training_mode": metrics.get("training_mode"),
            "trained_on": metrics.get("trained_on"),
            "real_samples": metrics.get("real_samples"),
            "synthetic_samples": metrics.get("synthetic_samples"),
            "synthetic_only": metrics.get("synthetic_only"),
            "public_data_only": metrics.get("public_data_only"),
            "is_active": resolved == str(Path(settings.ML_MODELS_PATH).resolve()),
        })
    return bundles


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
            [sys.executable, str(TRAINING_SCRIPT_PATH), "--force"],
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


@router.get("/evaluation/bundles")
async def list_evaluation_bundles(
    current_user: User = Depends(require_admin()),
):
    return _discover_model_bundles()


@router.post("/evaluation/run")
async def run_bundle_evaluation(
    file: UploadFile = File(...),
    bundle_paths: Optional[List[str]] = Form(default=None),
    sample: Optional[int] = Form(default=None),
    top_n: int = Form(default=20),
    current_user: User = Depends(require_admin()),
):
    if not EVALUATION_SCRIPT_PATH.exists():
        raise HTTPException(status_code=500, detail="Evaluation script is not available")

    available_bundles = _discover_model_bundles()
    available_paths = {bundle["path"] for bundle in available_bundles}
    selected_paths = bundle_paths or [bundle["path"] for bundle in available_bundles if bundle["is_active"]] or [bundle["path"] for bundle in available_bundles]

    invalid = [path for path in selected_paths if path not in available_paths]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Unknown bundle path(s): {invalid}")
    if not selected_paths:
        raise HTTPException(status_code=400, detail="No model bundles available for evaluation")

    suffix = Path(file.filename or "dataset.csv").suffix or ".csv"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
        temp_path = Path(handle.name)
        content = await file.read()
        handle.write(content)

    try:
        cmd = [
            sys.executable,
            str(EVALUATION_SCRIPT_PATH),
            "--csv", str(temp_path),
            "--top-n", str(top_n),
            "--stdout-json",
        ]
        if sample:
            cmd.extend(["--sample", str(sample)])
        for bundle_path in selected_paths:
            cmd.extend(["--models-dir", bundle_path])

        result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(REPO_ROOT))
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "Evaluation failed").strip()
            raise HTTPException(status_code=500, detail=detail)

        try:
            report = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise HTTPException(status_code=500, detail="Evaluation report could not be parsed")

        return report
    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except Exception:
            pass
