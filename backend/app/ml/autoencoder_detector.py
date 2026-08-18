import os
import numpy as np
import joblib
from typing import Dict, Any
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.pipeline import Pipeline
from app.config import settings
import structlog

logger = structlog.get_logger()

MODEL_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "autoencoder.pkl")
SCALER_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "autoencoder_scaler.pkl")


class PCAReconstructor:
    def __init__(self, pca: PCA, n_features: int):
        self.pca = pca
        self.n_features = n_features

    def predict(self, X: np.ndarray, verbose: int = 0) -> np.ndarray:
        return self.pca.inverse_transform(self.pca.transform(X))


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
                # Older Colab bundles may have serialized this fallback class as
                # __main__.PCAReconstructor. Expose it there before unpickling.
                import __main__
                if not hasattr(__main__, "PCAReconstructor"):
                    __main__.PCAReconstructor = PCAReconstructor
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

            autoencoder.fit(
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

        reconstructions = self._reconstruct(X_scaled)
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
        pca = PCA(n_components=min(8, self.input_dim))
        pca.fit(X_scaled)
        self.model = PCAReconstructor(pca, self.input_dim)

    def _reconstruct(self, X_scaled: np.ndarray) -> np.ndarray:
        if self.model is None:
            return X_scaled
        return self.model.predict(X_scaled)

    def predict(self, features: np.ndarray) -> float:
        if not self.is_loaded or self.model is None:
            return settings.ANOMALY_DETECTOR_FAIL_SCORE

        try:
            scaled = self.scaler.transform(features.reshape(1, -1))
            reconstructed = self.model.predict(scaled)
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
            reconstructed = self.model.predict(scaled)
            return float(np.mean((scaled - reconstructed) ** 2))
        except Exception:
            return 0.0


autoencoder_detector = AutoencoderDetector()
