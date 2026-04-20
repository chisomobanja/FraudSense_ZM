import os
import numpy as np
import joblib
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from typing import Tuple
import structlog

logger = structlog.get_logger()

MODEL_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "anomaly_detector.pkl")
SCALER_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "anomaly_scaler.pkl")


class AnomalyDetector:
    def __init__(self):
        self.model: IsolationForest = None
        self.scaler: StandardScaler = None
        self.is_loaded = False

    def load(self) -> bool:
        if os.path.exists(MODEL_PATH) and os.path.exists(SCALER_PATH):
            try:
                self.model = joblib.load(MODEL_PATH)
                self.scaler = joblib.load(SCALER_PATH)
                self.is_loaded = True
                logger.info("anomaly_detector_loaded")
                return True
            except Exception as e:
                logger.error("anomaly_detector_load_failed", error=str(e))
        return False

    def train(self, X: np.ndarray) -> dict:
        from app.ml.feature_engineering import extract_features

        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)

        self.model = IsolationForest(
            n_estimators=200,
            contamination=0.05,
            max_samples="auto",
            random_state=42,
            n_jobs=-1,
        )
        self.model.fit(X_scaled)

        scores = -self.model.score_samples(X_scaled)
        anomaly_rate = float((self.model.predict(X_scaled) == -1).mean())

        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        joblib.dump(self.model, MODEL_PATH)
        joblib.dump(self.scaler, SCALER_PATH)
        self.is_loaded = True

        metrics = {
            "anomaly_rate": anomaly_rate,
            "mean_anomaly_score": float(scores.mean()),
            "max_anomaly_score": float(scores.max()),
        }
        logger.info("anomaly_detector_trained", metrics=metrics)
        return metrics

    def predict(self, features: np.ndarray) -> float:
        if not self.is_loaded:
            return 0.3

        try:
            features_2d = features.reshape(1, -1)
            scaled = self.scaler.transform(features_2d)
            raw_score = float(-self.model.score_samples(scaled)[0])
            normalized = float(np.clip((raw_score - 0.3) / 0.7, 0.0, 1.0))
            return normalized
        except Exception:
            return 0.3


anomaly_detector = AnomalyDetector()
