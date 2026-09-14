"""
Auto-retrain trigger - fires a background model retrain after every N new
confirmed screenshot annotations, giving the system continuous learning from
real data without manual intervention.
"""
import os
import sys
import subprocess
import structlog
from pathlib import Path

from app.config import settings

logger = structlog.get_logger()

# Retrain every N confirmed annotations.  Keep low early on so the model
# improves quickly as the first real samples come in.
RETRAIN_EVERY_N = int(os.environ.get("RETRAIN_EVERY_N", "10"))
REPO_ROOT = Path(__file__).resolve().parents[3]
TRAINING_SCRIPT_PATH = REPO_ROOT / "backend" / "scripts" / "train_models.py"


async def maybe_trigger_retrain(annotated_count: int) -> bool:
    """
    Called after each annotation is confirmed.
    Returns True if a retrain was triggered, False otherwise.
    """
    if annotated_count > 0 and annotated_count % RETRAIN_EVERY_N == 0:
        logger.info(
            "auto_retrain_triggered",
            annotated_count=annotated_count,
            threshold=RETRAIN_EVERY_N,
        )
        _run_retrain_subprocess()
        return True
    return False


def _run_retrain_subprocess():
    """
    Spawn train_models.py in a background subprocess (non-blocking).
    Mirrors what the /models/retrain endpoint does, but fully automated.
    """
    lock_file = os.path.join(settings.ML_MODELS_PATH, "training.lock")
    if os.path.exists(lock_file):
        # Try to see if we can acquire it; if not, it's truly locked
        import fcntl
        try:
            f = open(lock_file, "w")
            fcntl.lockf(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.lockf(f, fcntl.LOCK_UN)
            f.close()
        except IOError:
            logger.info("auto_retrain_skipped_already_running")
            return

    try:
        subprocess.Popen(
            [sys.executable, str(TRAINING_SCRIPT_PATH), "--force"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        logger.info("auto_retrain_subprocess_started", script=str(TRAINING_SCRIPT_PATH))
    except Exception as e:
        logger.error("auto_retrain_subprocess_failed", error=str(e))
