"""
Model Versioning & Git LFS Integration for FraudSense.

Manages versioned model artifacts on disk with support for:
- Tagged version directories (v_YYYYMMDD_HHMMSS/)
- Git LFS tracking for large .pkl files
- Rollback to any historical version
- Automatic cleanup of old versions (keep last N)

This integrates with model_manager.py and the Models API (/api/v1/models).

## Git LFS Setup

Run once per repo:
```bash
git lfs track "backend/ml_models/*.pkl"
git lfs track "backend/ml_models/*.npy"
git add .gitattributes
git commit -m "track ML model files with Git LFS"
```

## Deployment workflow

```bash
# 1. Train new models (in Colab or locally)
python scripts/train_models.py --csv data.csv --force

# 2. Version tag gets auto-generated (YYYYMMDD_HHMMSS)
#    Models are saved to ML_MODELS_PATH/ with manifest in metrics.json

# 3. Commit to Git LFS
git add backend/ml_models/.
git commit -m "deploy models v{version_tag}"
git push

# 4. On the server, pull models
git lfs pull
# Restart services or wait for auto-reload

# 5. Rollback if needed
curl -X POST http://localhost:8000/api/v1/models/rollback/{version_tag}
```
"""
import os
import json
import shutil
import glob
import structlog
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any

logger = structlog.get_logger()

# How many historical versions to keep on disk (beyond current)
MAX_HISTORY_VERSIONS = 5

# File patterns to version (everything in ML_MODELS_PATH)
VERSIONED_EXTENSIONS = {".pkl", ".npy", ".json"}


def get_model_dir() -> str:
    return os.environ.get("ML_MODELS_PATH", "/app/ml_models")


def get_metrics_path() -> str:
    return os.path.join(get_model_dir(), "metrics.json")


def get_history_path() -> str:
    return os.path.join(get_model_dir(), "history.json")


def get_version_tag() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def snapshot_current_models(version_tag: Optional[str] = None) -> str:
    """
    Creates a timestamped snapshot of the current model directory.
    This is called during retrain to preserve the previous model set
    before overwriting with new models.
    """
    model_dir = get_model_dir()
    tag = version_tag or get_version_tag()
    snapshot_dir = os.path.join(model_dir, f"v_{tag}")

    if os.path.exists(snapshot_dir):
        logger.warning("snapshot_already_exists", path=snapshot_dir)
        return snapshot_dir

    os.makedirs(snapshot_dir, exist_ok=True)

    for ext in VERSIONED_EXTENSIONS:
        for f in glob.glob(os.path.join(model_dir, f"*{ext}")):
            basename = os.path.basename(f)
            if basename.startswith("v_") or basename in ("training.lock",):
                continue
            shutil.copy2(f, os.path.join(snapshot_dir, basename))

    file_count = len(os.listdir(snapshot_dir))
    logger.info("model_snapshot_created", path=snapshot_dir, files=file_count)
    return snapshot_dir


def restore_from_snapshot(version_tag: str) -> bool:
    """
    Restores models from a snapshot directory (rollback).
    """
    model_dir = get_model_dir()
    snapshot_dir = os.path.join(model_dir, f"v_{version_tag}")

    if not os.path.isdir(snapshot_dir):
        logger.error("snapshot_not_found", path=snapshot_dir)
        return False

    for f in os.listdir(snapshot_dir):
        src = os.path.join(snapshot_dir, f)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(model_dir, f))

    logger.info("model_restored_from_snapshot", version=version_tag)
    return True


def list_versions() -> List[Dict[str, Any]]:
    """
    Lists all available model versions (from history + snapshots on disk).
    """
    model_dir = get_model_dir()
    history = []
    history_path = get_history_path()
    if os.path.exists(history_path):
        try:
            with open(history_path) as f:
                history = json.load(f)
        except Exception:
            pass

    snapshot_dirs = sorted(glob.glob(os.path.join(model_dir, "v_*")))
    snapshot_versions = []
    for sd in snapshot_dirs:
        tag = os.path.basename(sd).replace("v_", "")
        if not any(h.get("version") == tag for h in history):
            snapshot_versions.append({
                "version": tag,
                "is_snapshot": True,
                "files": len(os.listdir(sd)),
            })

    return history + snapshot_versions


def rotate_snapshots(max_keep: int = MAX_HISTORY_VERSIONS):
    """
    Removes old version snapshots beyond max_keep.
    """
    model_dir = get_model_dir()
    snapshot_dirs = sorted(glob.glob(os.path.join(model_dir, "v_*")))

    if len(snapshot_dirs) <= max_keep:
        return

    for sd in snapshot_dirs[:-max_keep]:
        try:
            shutil.rmtree(sd)
            logger.info("removed_old_snapshot", path=sd)
        except Exception as e:
            logger.warning("failed_remove_snapshot", path=sd, error=str(e))


def generate_gitattributes() -> str:
    """
    Returns the content for .gitattributes needed for Git LFS tracking
    of model artifacts.
    """
    return """# FraudSense ML Model Artifacts (Git LFS)
backend/ml_models/*.pkl filter=lfs diff=lfs merge=lfs -text
backend/ml_models/*.npy filter=lfs diff=lfs merge=lfs -text
backend/ml_models/*.joblib filter=lfs diff=lfs merge=lfs -text
*.pkl filter=lfs diff=lfs merge=lfs -text
*.npy filter=lfs diff=lfs merge=lfs -text
*.joblib filter=lfs diff=lfs merge=lfs -text
"""
