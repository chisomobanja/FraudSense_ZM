import os
import numpy as np
import joblib
from sklearn.covariance import EllipticEnvelope
from typing import Tuple, Dict
from app.config import settings
import structlog

logger = structlog.get_logger()

MODEL_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "behavioral_model.pkl")


BEHAVIORAL_FEATURE_COUNT = 6
SUPPORT_FRACTION = 0.9


class BehavioralModel:
    """Detects account takeover by comparing current transaction pattern
    against the account's historical baseline.

    Uses first 6 features: amount, log_amount, hour, dow, weekend, night.
    """

    def __init__(self):
        self.model: EllipticEnvelope = None
        self.is_loaded = False

    def load(self, path: str = None) -> bool:
        """Load a trained behavioral model from disk."""
        load_path = path or MODEL_PATH
        if os.path.exists(load_path):
            try:
                self.model = joblib.load(load_path)
                self.is_loaded = True
                logger.info("behavioral_model_loaded", path=load_path)
                return True
            except Exception as e:
                logger.error("behavioral_model_load_failed", error=str(e))
        return False

    def save(self, path: str = None) -> None:
        """Persist the current behavioral model to disk."""
        save_path = path or MODEL_PATH
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        joblib.dump(self.model, save_path)
        logger.info("behavioral_model_saved", path=save_path)

    def train(self, X: np.ndarray) -> dict:
        """
        Train the behavioral model on historical transaction features.

        Args:
            X: Feature matrix with at least BEHAVIORAL_FEATURE_COUNT columns

        Returns:
            Dictionary with status
        """
        self.model = EllipticEnvelope(
            contamination=settings.BEHAVIORAL_CONTAMINATION,
            random_state=42,
            support_fraction=SUPPORT_FRACTION,
        )
        X_trimmed = X[:, :BEHAVIORAL_FEATURE_COUNT]
        self.model.fit(X_trimmed)

        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        joblib.dump(self.model, MODEL_PATH)
        self.is_loaded = True
        logger.info("behavioral_model_trained")
        return {"status": "trained"}

    def score(self, features: np.ndarray) -> float:
        """
        Score a transaction's deviation from historical behavior.

        Args:
            features: Feature vector for the transaction

        Returns:
            Score from 0.0 (normal) to 1.0 (anomalous)
        """
        if not self.is_loaded:
            return settings.BEHAVIORAL_MODEL_FAIL_SCORE

        try:
            f = features[:BEHAVIORAL_FEATURE_COUNT].reshape(1, -1)
            decision = float(self.model.decision_function(f)[0])
            score = float(np.clip(1 - (decision + 1) / 2, 0.0, 1.0))
            return score
        except Exception:
            return settings.BEHAVIORAL_MODEL_FAIL_SCORE


behavioral_model = BehavioralModel()
