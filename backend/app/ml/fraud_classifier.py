import os
import numpy as np
import joblib
import xgboost as xgb
from typing import Tuple, List
from app.ml.feature_engineering import extract_features, FEATURE_NAMES
from app.config import settings
import structlog

logger = structlog.get_logger()

MODEL_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "fraud_classifier.pkl")


class FraudClassifier:
    def __init__(self):
        self.model: xgb.XGBClassifier = None
        self.is_loaded = False

    def load(self, path: str = None) -> bool:
        load_path = path or MODEL_PATH
        if os.path.exists(load_path):
            try:
                self.model = joblib.load(load_path)
                self.is_loaded = True
                logger.info("fraud_classifier_loaded", path=load_path)
                return True
            except Exception as e:
                logger.error("fraud_classifier_load_failed", error=str(e))
        return False

    def save(self, path: str = None) -> None:
        save_path = path or MODEL_PATH
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        joblib.dump(self.model, save_path)
        logger.info("fraud_classifier_saved", path=save_path)

    def train(self, X: np.ndarray, y: np.ndarray) -> dict:
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import precision_score, recall_score, f1_score, roc_auc_score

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

        metrics = {
            "precision": float(precision_score(y_val, y_pred, zero_division=0)),
            "recall": float(recall_score(y_val, y_pred, zero_division=0)),
            "f1": float(f1_score(y_val, y_pred, zero_division=0)),
            "auc": float(roc_auc_score(y_val, y_prob)),
        }

        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        joblib.dump(self.model, MODEL_PATH)
        self.is_loaded = True
        logger.info("fraud_classifier_trained", metrics=metrics)
        return metrics

    def predict(self, transaction: dict) -> Tuple[float, List[str]]:
        if not self.is_loaded:
            return settings.FRAUD_CLASSIFIER_FAIL_SCORE, ["model_not_loaded"]

        features = extract_features(transaction).reshape(1, -1)
        prob = float(self.model.predict_proba(features)[0, 1])

        reasons = self._explain(transaction, features[0], prob)
        return prob, reasons

    def predict_batch(self, transactions: list) -> List[Tuple[float, List[str]]]:
        if not self.is_loaded:
            return [(settings.FRAUD_CLASSIFIER_FAIL_SCORE, ["model_not_loaded"]) for _ in transactions]
        results = []
        for t in transactions:
            results.append(self.predict(t))
        return results

    def _explain(self, transaction: dict, features: np.ndarray, score: float) -> List[str]:
        reasons = []
        if score > 0.8:
            reasons.append("Very high fraud probability from classifier")
        elif score > 0.6:
            reasons.append("Elevated fraud probability from classifier")

        amount = transaction.get("amount", 0)
        if amount > 10000:
            reasons.append(f"Large transaction: {amount} ZMW")
        if transaction.get("is_vpn"):
            reasons.append("VPN/anonymizer detected")
        if transaction.get("is_proxy"):
            reasons.append("Proxy server detected")

        hour = features[2]
        if hour < 5 or hour >= 23:
            reasons.append(f"Unusual transaction time: {int(hour)}:00")

        mc = transaction.get("merchant_category", "")
        if mc in ("betting_gambling", "crypto_exchange"):
            reasons.append(f"High-risk merchant category: {mc}")

        if not reasons:
            reasons.append("Flagged by fraud classifier")
        return reasons

    def get_feature_importance(self) -> dict:
        if not self.is_loaded:
            return {}
        importance = self.model.feature_importances_
        return dict(zip(FEATURE_NAMES, [float(v) for v in importance]))


fraud_classifier = FraudClassifier()
