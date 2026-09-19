import os
import numpy as np
import joblib
import xgboost as xgb
from typing import Tuple, List, Dict
from app.ml.feature_engineering import extract_features, FEATURE_NAMES
from app.config import settings
import structlog
from contextvars import ContextVar

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")
logger = structlog.get_logger()

MODEL_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "fraud_classifier.pkl")


class FraudClassificationThresholds:
    VERY_HIGH_SCORE = 0.8
    ELEVATED_SCORE = 0.6
    LARGE_TRANSACTION_AMOUNT = 10000
    UNUSUAL_HOUR_START = 5
    UNUSUAL_HOUR_END = 23
    HIGH_RISK_MERCHANTS = ("betting_gambling", "crypto_exchange")


class FraudClassifier:
    """
    XGBoost-based fraud classification model.

    Provides training, inference, and explainability for transaction fraud scoring.
    Models are persisted to disk and can be loaded on initialization.

    Attributes:
        model: Trained XGBClassifier instance
        is_loaded: Boolean indicating if model is ready for inference
    """

    def __init__(self):
        self.model: xgb.XGBClassifier = None
        self.decision_threshold: float = 0.5
        # True only when the threshold was tuned by training and persisted with the
        # model; an untuned 0.5 default must never drive automated escalation.
        self.threshold_tuned: bool = False
        self.is_loaded = False

    def load(self, path: str = None) -> bool:
        """
        Load a trained model from disk.

        Args:
            path: Optional custom path to model file. Defaults to MODEL_PATH.

        Returns:
            True if model loaded successfully, False otherwise.
        """
        load_path = path or MODEL_PATH
        request_id = request_id_ctx.get()
        if os.path.exists(load_path):
            try:
                payload = joblib.load(load_path)
                if isinstance(payload, dict) and "model" in payload:
                    self.model = payload["model"]
                    self.decision_threshold = float(payload.get("decision_threshold", 0.5))
                    self.threshold_tuned = "decision_threshold" in payload
                else:
                    self.model = payload
                    self.threshold_tuned = False
                self.is_loaded = True
                logger.info("fraud_classifier_loaded", path=load_path, request_id=request_id)
                return True
            except Exception as e:
                logger.error("fraud_classifier_load_failed", error=str(e), request_id=request_id)
        return False

    def save(self, path: str = None) -> None:
        """Persist the current model to disk."""
        save_path = path or MODEL_PATH
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        joblib.dump({"model": self.model, "decision_threshold": self.decision_threshold}, save_path)
        logger.info("fraud_classifier_saved", path=save_path)

    def train(self, X: np.ndarray, y: np.ndarray) -> dict:
        """
        Train the XGBoost classifier on labeled transaction data.

        Args:
            X: Feature matrix of shape (n_samples, n_features)
            y: Label vector where 1 = fraud, 0 = legitimate

        Returns:
            Dictionary with precision, recall, f1, and auc metrics
        """
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score

        request_id = request_id_ctx.get()
        logger.info(
            "fraud_classifier_training_started",
            request_id=request_id,
            training_samples=len(X),
            positive_samples=(y == 1).sum(),
        )

        X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

        scale_pos_weight = (y_train == 0).sum() / max((y_train == 1).sum(), 1)

        self.model = xgb.XGBClassifier(
            n_estimators=settings.XGB_N_ESTIMATORS,
            max_depth=settings.XGB_MAX_DEPTH,
            learning_rate=settings.XGB_LEARNING_RATE,
            subsample=settings.XGB_SUBSAMPLE,
            colsample_bytree=settings.XGB_COLSAMPLE_BYTREE,
            scale_pos_weight=scale_pos_weight,
            use_label_encoder=False,
            eval_metric="auc",
            random_state=42,
            n_jobs=-1,
        )
        self.model.fit(
            X_train, y_train,
            eval_set=[(X_val, y_val)],
            verbose=False,
        )

        y_pred = self.model.predict(X_val)
        y_prob = self.model.predict_proba(X_val)[:, 1]
        thresholds = np.linspace(0.05, 0.95, 19)
        best_threshold = 0.5
        best_f1 = -1.0
        for threshold in thresholds:
            threshold_pred = (y_prob >= threshold).astype(int)
            threshold_f1 = f1_score(y_val, threshold_pred, zero_division=0)
            if threshold_f1 > best_f1:
                best_f1 = float(threshold_f1)
                best_threshold = float(threshold)
        self.decision_threshold = best_threshold

        metrics = {
            "precision": float(precision_score(y_val, y_pred, zero_division=0)),
            "recall": float(recall_score(y_val, y_pred, zero_division=0)),
            "f1": float(f1_score(y_val, y_pred, zero_division=0)),
            "auc": float(roc_auc_score(y_val, y_prob)),
            "decision_threshold": self.decision_threshold,
            "best_validation_f1": best_f1,
        }

        # Persist model *and* tuned threshold; dumping the bare model dropped the
        # threshold on the next load.
        self.threshold_tuned = True
        self.save(MODEL_PATH)
        self.is_loaded = True
        logger.info("fraud_classifier_trained", metrics=metrics, request_id=request_id)
        return metrics

    def predict(self, transaction: dict) -> Tuple[float, List[str]]:
        """
        Classify a single transaction as fraud or legitimate.

        Args:
            transaction: Transaction dict with fields like amount, sender, merchant_category

        Returns:
            Tuple of (fraud_probability, reasons list)
            Probability ranges 0.0 (legitimate) to 1.0 (fraud)

        Raises:
            ValueError: If transaction dict missing required fields
        """
        if not self.is_loaded or self.model is None:
            return settings.FRAUD_CLASSIFIER_FAIL_SCORE, ["model_not_loaded"]

        features = extract_features(transaction).reshape(1, -1)
        prob = float(self.model.predict_proba(features)[0, 1])

        reasons = self._explain(transaction, features[0], prob)
        if prob >= self.decision_threshold:
            reasons.insert(0, f"Classifier exceeded tuned threshold ({self.decision_threshold:.2f})")
        return prob, reasons

    def predict_batch(self, transactions: list) -> List[Tuple[float, List[str]]]:
        """
        Classify multiple transactions.

        Args:
            transactions: List of transaction dicts

        Returns:
            List of (fraud_probability, reasons) tuples
        """
        if not self.is_loaded:
            return [(settings.FRAUD_CLASSIFIER_FAIL_SCORE, ["model_not_loaded"]) for _ in transactions]
        results = []
        for t in transactions:
            results.append(self.predict(t))
        return results

    def _explain(self, transaction: dict, features: np.ndarray, score: float) -> List[str]:
        """Generate human-readable reasons for the fraud score."""
        reasons = []
        thresholds = FraudClassificationThresholds

        if score > thresholds.VERY_HIGH_SCORE:
            reasons.append("Very high fraud probability from classifier")
        elif score > thresholds.ELEVATED_SCORE:
            reasons.append("Elevated fraud probability from classifier")

        amount = transaction.get("amount", 0)
        if amount > thresholds.LARGE_TRANSACTION_AMOUNT:
            reasons.append(f"Large transaction: {amount} ZMW")
        if transaction.get("is_vpn"):
            reasons.append("VPN/anonymizer detected")
        if transaction.get("is_proxy"):
            reasons.append("Proxy server detected")

        hour = features[2]
        if hour < thresholds.UNUSUAL_HOUR_START or hour >= thresholds.UNUSUAL_HOUR_END:
            reasons.append(f"Unusual transaction time: {int(hour)}:00")

        mc = transaction.get("merchant_category", "")
        if mc in thresholds.HIGH_RISK_MERCHANTS:
            reasons.append(f"High-risk merchant category: {mc}")

        if not reasons:
            reasons.append("Flagged by fraud classifier")
        return reasons

    def get_feature_importance(self) -> Dict[str, float]:
        """
        Get feature importance scores from the trained model.

        Returns:
            Dictionary mapping feature names to importance scores
        """
        if not self.is_loaded:
            return {}
        importance = self.model.feature_importances_
        return dict(zip(FEATURE_NAMES, [float(v) for v in importance]))


fraud_classifier = FraudClassifier()
