import os
import numpy as np
import joblib
from typing import Tuple, Dict, Any
from sklearn.preprocessing import StandardScaler
from app.config import settings
import structlog

logger = structlog.get_logger()

MODEL_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "autoencoder.pkl")
SCALER_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "autoencoder_scaler.pkl")


class AutoencoderDetector:
    def __init__(self):
        self.model = None
        self.scaler = None
        self.threshold = None
        self.is_loaded = False
        self.input_dim = 19

    def load(self) -> bool:
        if os.path.exists(MODEL_PATH) and os.path.exists(SCALER_PATH):
            try:
                data = joblib.load(MODEL_PATH)
                self.model = data.get("model")
                self.threshold = data.get("threshold", 0.5)
                self.scaler = joblib.load(SCALER_PATH)
                self.is_loaded = True
                logger.info("autoencoder_loaded")
                return True
            except Exception as e:
                logger.error("autoencoder_load_failed", error=str(e))
        return False

    def save(self):
        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        joblib.dump({"model": self.model, "threshold": self.threshold}, MODEL_PATH)
        joblib.dump(self.scaler, SCALER_PATH)
        logger.info("autoencoder_saved")

    def train(self, X: np.ndarray) -> Dict[str, Any]:
        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)
        self.input_dim = X.shape[1]

        try:
            from tensorflow import keras
            from tensorflow.keras import layers

            input_layer = layers.Input(shape=(self.input_dim,))
            encoded = layers.Dense(12, activation="relu")(input_layer)
            encoded = layers.Dense(8, activation="relu")(encoded)
            encoded = layers.Dense(4, activation="relu")(encoded)
            decoded = layers.Dense(8, activation="relu")(encoded)
            decoded = layers.Dense(12, activation="relu")(decoded)
            decoded = layers.Dense(self.input_dim, activation="linear")(decoded)

            autoencoder = keras.Model(input_layer, decoded)
            autoencoder.compile(optimizer=keras.optimizers.Adam(learning_rate=0.001), loss="mse")

            history = autoencoder.fit(
                X_scaled, X_scaled,
                epochs=100,
                batch_size=32,
                validation_split=0.2,
                verbose=0,
                callbacks=[keras.callbacks.EarlyStopping(patience=5, restore_best_weights=True)],
            )
            self.model = autoencoder

        except ImportError:
            logger.warning("tensorflow not installed, using sklearn PCA-based reconstruction")
            self._train_sklearn(X_scaled)

        reconstructions = self.model.predict(X_scaled, verbose=0) if hasattr(self.model, "predict") else X_scaled
        mse = np.mean((X_scaled - reconstructions) ** 2, axis=1)
        self.threshold = float(np.percentile(mse, 95))

        self.save()
        self.is_loaded = True

        return {
            "threshold": self.threshold,
            "mean_reconstruction_error": float(np.mean(mse)),
            "max_reconstruction_error": float(np.max(mse)),
            "anomaly_rate": float((mse > self.threshold).mean()),
        }

    def _train_sklearn(self, X_scaled: np.ndarray):
        from sklearn.decomposition import PCA
        from sklearn.pipeline import Pipeline

        pca = PCA(n_components=min(8, self.input_dim))
        self.model = Pipeline([
            ("pca", pca),
            ("inverse_pca", PCA(n_components=self.input_dim)),
        ])
        X_pca = pca.fit_transform(X_scaled)
        self.model.named_steps["inverse_pca"].mean_ = np.zeros(self.input_dim)
        self.model.named_steps["inverse_pca"].components_ = pca.components_.copy()
        self.model.named_steps["inverse_pca"].components_ = pca.components_.T @ np.linalg.pinv(
            pca.components_ @ pca.components_.T
        ) @ pca.components_
        self.model.fit(X_scaled, X_scaled)

    def predict(self, features: np.ndarray) -> float:
        if not self.is_loaded or self.model is None:
            return settings.ANOMALY_DETECTOR_FAIL_SCORE

        try:
            scaled = self.scaler.transform(features.reshape(1, -1))
            reconstructed = self.model.predict(scaled, verbose=0) if hasattr(self.model, "predict") else self.model.predict(scaled)
            mse = float(np.mean((scaled - reconstructed) ** 2))
            anomaly_score = float(np.clip(mse / (self.threshold * 2), 0.0, 1.0))
            return anomaly_score
        except Exception as e:
            logger.warning("autoencoder_prediction_failed", error=str(e))
            return settings.ANOMALY_DETECTOR_FAIL_SCORE

    def get_reconstruction_error(self, features: np.ndarray) -> float:
        if not self.is_loaded:
            return 0.0
        try:
            scaled = self.scaler.transform(features.reshape(1, -1))
            reconstructed = self.model.predict(scaled, verbose=0) if hasattr(self.model, "predict") else self.model.predict(scaled)
            return float(np.mean((scaled - reconstructed) ** 2))
        except Exception:
            return 0.0


autoencoder_detector = AutoencoderDetector()
