import os
import numpy as np
import joblib
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from typing import Tuple, Dict
from app.config import settings
import structlog

logger = structlog.get_logger()

MODEL_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "anomaly_detector.pkl")
SCALER_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "anomaly_scaler.pkl")

ANOMALY_SCORE_LOWER_BOUND = 0.3
ANOMALY_SCORE_UPPER_BOUND = 0.7


class AnomalyDetector:
    def __init__(self):
        self.model: IsolationForest = None
        self.scaler: StandardScaler = None
        self.is_loaded = False

    def load(self, path: str = None) -> bool:
        load_path = path or MODEL_PATH
        scaler_path = load_path.replace(".pkl", "_scaler.pkl") if path else SCALER_PATH
        
        if os.path.exists(load_path) and os.path.exists(scaler_path):
            try:
                self.model = joblib.load(load_path)
                self.scaler = joblib.load(scaler_path)
                self.is_loaded = True
                logger.info("anomaly_detector_loaded", path=load_path)
                return True
            except Exception as e:
                logger.error("anomaly_detector_load_failed", error=str(e))
        return False

    def save(self, path: str = None) -> None:
        save_path = path or MODEL_PATH
        scaler_path = save_path.replace(".pkl", "_scaler.pkl") if path else SCALER_PATH
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        joblib.dump(self.model, save_path)
        joblib.dump(self.scaler, scaler_path)
        logger.info("anomaly_detector_saved", path=save_path)

    def train(self, X: np.ndarray) -> dict:
        from app.ml.feature_engineering import extract_features

        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)

        self.model = IsolationForest(
            n_estimators=settings.ANOMALY_N_ESTIMATORS,
            contamination=settings.ANOMALY_CONTAMINATION,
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
            return settings.ANOMALY_DETECTOR_FAIL_SCORE

        try:
            features_2d = features.reshape(1, -1)
            scaled = self.scaler.transform(features_2d)
            raw_score = float(-self.model.score_samples(scaled)[0])
            normalized = float(np.clip((raw_score - ANOMALY_SCORE_LOWER_BOUND) / ANOMALY_SCORE_UPPER_BOUND, 0.0, 1.0))
            return normalized
        except Exception:
            return settings.ANOMALY_DETECTOR_FAIL_SCORE


anomaly_detector = AnomalyDetector()
