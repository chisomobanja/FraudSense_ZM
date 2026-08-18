import os
import numpy as np
import joblib
from typing import Tuple, List, Dict, Any
from app.ml.feature_engineering import extract_features, FEATURE_NAMES
from app.config import settings
import structlog

logger = structlog.get_logger()

MODEL_DIR = os.environ.get("ML_MODELS_PATH", "/app/ml_models")
RF_PATH = os.path.join(MODEL_DIR, "random_forest.pkl")
LGB_PATH = os.path.join(MODEL_DIR, "lightgbm_classifier.pkl")
NN_PATH = os.path.join(MODEL_DIR, "neural_network.keras")
NN_SCALER_PATH = os.path.join(MODEL_DIR, "neural_network_scaler.pkl")
NN_MLP_PATH = os.path.join(MODEL_DIR, "neural_network_mlp.pkl")
ENSEMBLE_WEIGHTS_PATH = os.path.join(MODEL_DIR, "ensemble_weights.json")

DEFAULT_ENSEMBLE_WEIGHTS = {
    "random_forest": 0.30,
    "xgboost": 0.40,
    "lightgbm": 0.20,
    "neural_network": 0.10,
}

RF_N_ESTIMATORS = 200
RF_MAX_DEPTH = 12
RF_MIN_SAMPLES_LEAF = 5

LGB_N_ESTIMATORS = 300
LGB_MAX_DEPTH = 8
LGB_LEARNING_RATE = 0.05
LGB_SUBSAMPLE = 0.8
LGB_COLSAMPLE_BYTREE = 0.8

NN_LAYER_SIZES = (64, 32, 16)
NN_DROPOUT_RATES = (0.3, 0.2)
NN_LEARNING_RATE = 0.001
NN_EPOCHS = 50
NN_BATCH_SIZE = 32
NN_EARLY_STOPPING_PATIENCE = 5
NN_CONFIDENCE_THRESHOLD = 0.5

MLP_HIDDEN_LAYERS = (64, 32, 16)
MLP_MAX_ITER = 200

TRAIN_TEST_SPLIT = 0.2


class EnhancedClassifier:
    def __init__(self):
        self.random_forest = None
        self.lightgbm = None
        self.neural_network = None
        self.nn_scaler = None
        self.ensemble_weights = dict(DEFAULT_ENSEMBLE_WEIGHTS)
        self.is_loaded = False

    def load(self) -> bool:
        success = False
        try:
            if os.path.exists(RF_PATH):
                self.random_forest = joblib.load(RF_PATH)
                logger.info("random_forest_loaded")
                success = True
        except Exception as e:
            logger.warning("random_forest_load_failed", error=str(e))

        try:
            if os.path.exists(LGB_PATH):
                self.lightgbm = joblib.load(LGB_PATH)
                logger.info("lightgbm_loaded")
                success = True
        except Exception as e:
            logger.warning("lightgbm_load_failed", error=str(e))

        try:
            if os.path.exists(NN_PATH) and os.path.exists(NN_SCALER_PATH):
                from tensorflow import keras
                self.neural_network = keras.models.load_model(NN_PATH)
                self.nn_scaler = joblib.load(NN_SCALER_PATH)
                logger.info("neural_network_loaded")
                success = True
            elif os.path.exists(NN_MLP_PATH) and os.path.exists(NN_SCALER_PATH):
                self.neural_network = joblib.load(NN_MLP_PATH)
                self.nn_scaler = joblib.load(NN_SCALER_PATH)
                logger.info("neural_network_mlp_loaded")
                success = True
        except Exception as e:
            logger.warning("neural_network_load_failed", error=str(e))

        if os.path.exists(ENSEMBLE_WEIGHTS_PATH):
            try:
                import json
                with open(ENSEMBLE_WEIGHTS_PATH) as f:
                    self.ensemble_weights.update(json.load(f))
            except Exception:
                pass

        self.is_loaded = success
        return success

    def train_random_forest(self, X: np.ndarray, y: np.ndarray) -> Dict[str, float]:
        """Train a Random Forest classifier for fraud detection."""
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score

        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=TRAIN_TEST_SPLIT, random_state=42, stratify=y
        )
        scale_pos_weight = (y_train == 0).sum() / max((y_train == 1).sum(), 1)

        self.random_forest = RandomForestClassifier(
            n_estimators=RF_N_ESTIMATORS,
            max_depth=RF_MAX_DEPTH,
            min_samples_leaf=RF_MIN_SAMPLES_LEAF,
            class_weight={0: 1, 1: scale_pos_weight},
            random_state=42,
            n_jobs=-1,
        )
        self.random_forest.fit(X_train, y_train)
        y_pred = self.random_forest.predict(X_val)
        y_prob = self.random_forest.predict_proba(X_val)[:, 1]

        metrics = {
            "precision": float(precision_score(y_val, y_pred, zero_division=0)),
            "recall": float(recall_score(y_val, y_pred, zero_division=0)),
            "f1": float(f1_score(y_val, y_pred, zero_division=0)),
            "auc": float(roc_auc_score(y_val, y_prob)),
        }
        os.makedirs(MODEL_DIR, exist_ok=True)
        joblib.dump(self.random_forest, RF_PATH)
        logger.info("random_forest_trained", metrics=metrics)
        return metrics

    def train_lightgbm(self, X: np.ndarray, y: np.ndarray) -> Dict[str, float]:
        """Train a LightGBM classifier for fraud detection."""
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score
        try:
            import lightgbm as lgb
        except ImportError:
            logger.warning("lightgbm not installed, skipping")
            return {}

        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=TRAIN_TEST_SPLIT, random_state=42, stratify=y
        )
        scale_pos_weight = (y_train == 0).sum() / max((y_train == 1).sum(), 1)

        self.lightgbm = lgb.LGBMClassifier(
            n_estimators=LGB_N_ESTIMATORS,
            max_depth=LGB_MAX_DEPTH,
            learning_rate=LGB_LEARNING_RATE,
            subsample=LGB_SUBSAMPLE,
            colsample_bytree=LGB_COLSAMPLE_BYTREE,
            scale_pos_weight=scale_pos_weight,
            random_state=42,
            n_jobs=-1,
            verbose=-1,
        )
        self.lightgbm.fit(X_train, y_train)
        y_pred = self.lightgbm.predict(X_val)
        y_prob = self.lightgbm.predict_proba(X_val)[:, 1]

        metrics = {
            "precision": float(precision_score(y_val, y_pred, zero_division=0)),
            "recall": float(recall_score(y_val, y_pred, zero_division=0)),
            "f1": float(f1_score(y_val, y_pred, zero_division=0)),
            "auc": float(roc_auc_score(y_val, y_prob)),
        }
        os.makedirs(MODEL_DIR, exist_ok=True)
        joblib.dump(self.lightgbm, LGB_PATH)
        logger.info("lightgbm_trained", metrics=metrics)
        return metrics

    def train_neural_network(self, X: np.ndarray, y: np.ndarray) -> Dict[str, float]:
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score
        from sklearn.preprocessing import StandardScaler
        try:
            from tensorflow import keras
            from tensorflow.keras import layers
        except ImportError:
            logger.warning("tensorflow not installed, using sklearn MLP")
            return self._train_mlp(X, y)

        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=TRAIN_TEST_SPLIT, random_state=42, stratify=y
        )

        self.nn_scaler = StandardScaler()
        X_train_scaled = self.nn_scaler.fit_transform(X_train)
        X_val_scaled = self.nn_scaler.transform(X_val)

        input_dim = X.shape[1]
        model = keras.Sequential([
            layers.Input(shape=(input_dim,)),
            layers.Dense(NN_LAYER_SIZES[0], activation="relu"),
            layers.Dropout(NN_DROPOUT_RATES[0]),
            layers.Dense(NN_LAYER_SIZES[1], activation="relu"),
            layers.Dropout(NN_DROPOUT_RATES[1]),
            layers.Dense(NN_LAYER_SIZES[2], activation="relu"),
            layers.Dense(1, activation="sigmoid"),
        ])
        model.compile(
            optimizer=keras.optimizers.Adam(learning_rate=NN_LEARNING_RATE),
            loss="binary_crossentropy",
            metrics=["accuracy"],
        )

        model.fit(
            X_train_scaled, y_train,
            validation_data=(X_val_scaled, y_val),
            epochs=NN_EPOCHS,
            batch_size=NN_BATCH_SIZE,
            verbose=0,
            callbacks=[keras.callbacks.EarlyStopping(patience=NN_EARLY_STOPPING_PATIENCE, restore_best_weights=True)],
        )

        y_prob = model.predict(X_val_scaled, verbose=0).flatten()
        y_pred = (y_prob > NN_CONFIDENCE_THRESHOLD).astype(int)

        metrics = {
            "precision": float(precision_score(y_val, y_pred, zero_division=0)),
            "recall": float(recall_score(y_val, y_pred, zero_division=0)),
            "f1": float(f1_score(y_val, y_pred, zero_division=0)),
            "auc": float(roc_auc_score(y_val, y_prob)),
        }

        os.makedirs(MODEL_DIR, exist_ok=True)
        model.save(NN_PATH)
        joblib.dump(self.nn_scaler, NN_SCALER_PATH)
        self.neural_network = model
        logger.info("neural_network_trained", metrics=metrics)
        return metrics

    def _train_mlp(self, X: np.ndarray, y: np.ndarray) -> Dict[str, float]:
        from sklearn.neural_network import MLPClassifier
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score
        from sklearn.preprocessing import StandardScaler

        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=TRAIN_TEST_SPLIT, random_state=42, stratify=y
        )

        self.nn_scaler = StandardScaler()
        X_train_scaled = self.nn_scaler.fit_transform(X_train)
        X_val_scaled = self.nn_scaler.transform(X_val)

        self.neural_network = MLPClassifier(
            hidden_layer_sizes=MLP_HIDDEN_LAYERS,
            activation="relu",
            solver="adam",
            max_iter=MLP_MAX_ITER,
            random_state=42,
        )
        self.neural_network.fit(X_train_scaled, y_train)
        y_pred = self.neural_network.predict(X_val_scaled)
        y_prob = self.neural_network.predict_proba(X_val_scaled)[:, 1]

        metrics = {
            "precision": float(precision_score(y_val, y_pred, zero_division=0)),
            "recall": float(recall_score(y_val, y_pred, zero_division=0)),
            "f1": float(f1_score(y_val, y_pred, zero_division=0)),
            "auc": float(roc_auc_score(y_val, y_prob)),
        }
        os.makedirs(MODEL_DIR, exist_ok=True)
        joblib.dump(self.neural_network, NN_MLP_PATH)
        joblib.dump(self.nn_scaler, NN_SCALER_PATH)
        logger.info("mlp_classifier_trained", metrics=metrics)
        return metrics

    def predict_proba(self, features: np.ndarray) -> Tuple[float, Dict[str, float]]:
        if not self.is_loaded:
            return settings.FRAUD_CLASSIFIER_FAIL_SCORE, {}

        scores = {}
        weights = self.ensemble_weights

        if "xgboost" in weights:
            try:
                from app.ml.fraud_classifier import fraud_classifier
                if fraud_classifier.is_loaded and fraud_classifier.model is not None:
                    features_2d = features.reshape(1, -1) if len(features.shape) == 1 else features
                    xgb_score = float(fraud_classifier.model.predict_proba(features_2d)[0, 1])
                    scores["xgboost"] = xgb_score
            except Exception:
                pass

        if self.random_forest is not None:
            try:
                prob = float(self.random_forest.predict_proba(features.reshape(1, -1))[0, 1])
                scores["random_forest"] = prob
            except Exception as e:
                logger.warning("rf_prediction_failed", error=str(e))

        if self.lightgbm is not None:
            try:
                prob = float(self.lightgbm.predict_proba(features.reshape(1, -1))[0, 1])
                scores["lightgbm"] = prob
            except Exception as e:
                logger.warning("lgb_prediction_failed", error=str(e))

        if self.neural_network is not None and self.nn_scaler is not None:
            try:
                scaled = self.nn_scaler.transform(features.reshape(1, -1))
                if hasattr(self.neural_network, "predict_proba"):
                    prob = float(self.neural_network.predict_proba(scaled)[0, 1])
                else:
                    prob = float(self.neural_network.predict(scaled, verbose=0).flatten()[0])
                scores["neural_network"] = prob
            except Exception as e:
                logger.warning("nn_prediction_failed", error=str(e))

        if not scores:
            return settings.FRAUD_CLASSIFIER_FAIL_SCORE, {}

        ensemble_score = sum(
            scores[m] * weights.get(m, 1.0 / len(scores))
            for m in scores
        )
        return min(ensemble_score, 1.0), scores

    def get_feature_importance(self) -> Dict[str, float]:
        importance = {}
        if self.random_forest is not None:
            rf_imp = self.random_forest.feature_importances_
            for i, name in enumerate(FEATURE_NAMES):
                if i < len(rf_imp):
                    importance[f"rf_{name}"] = float(rf_imp[i])
        if self.lightgbm is not None:
            lgb_imp = self.lightgbm.feature_importances_
            for i, name in enumerate(FEATURE_NAMES):
                if i < len(lgb_imp):
                    importance[f"lgb_{name}"] = float(lgb_imp[i])
        return importance


enhanced_classifier = EnhancedClassifier()
