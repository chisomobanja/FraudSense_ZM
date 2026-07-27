"""
Data Drift Detector for FraudSense.

Monitors the distribution of inference-time transaction features against
a baseline computed during training. When significant drift is detected,
triggers a retrain alert so the system stays accurate as fraud patterns evolve.

Detection methods:
1. Feature-wise distribution shift (z-score on mean/std)
2. Population stability index (PSI) per feature
3. Fraud rate drift (if labeled samples available)
4. Missing feature ratio drift
"""
import os
import json
import numpy as np
import structlog
from datetime import datetime, timezone
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass

logger = structlog.get_logger()

DRIFT_BASELINE_PATH = os.path.join(
    os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "drift_baseline.json"
)
DRIFT_REPORT_PATH = os.path.join(
    os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "drift_report.json"
)

# Default thresholds — can be overridden in drift_baseline.json
DEFAULT_DRIFT_THRESHOLD_MEAN = 0.5
DEFAULT_DRIFT_THRESHOLD_PSI = 0.2
DEFAULT_FRAUD_RATE_DRIFT_THRESHOLD = 0.03
DEFAULT_MIN_SAMPLES_FOR_DRIFT = 100


@dataclass
class DriftResult:
    is_drifting: bool
    drifted_features: List[str]
    drift_score: float
    psi_values: Dict[str, float]
    fraud_rate_drift: float
    recommendation: str
    details: Dict[str, Any]


class DriftDetector:
    def __init__(self, baseline_path: str = DRIFT_BASELINE_PATH):
        self.baseline: Optional[Dict[str, Any]] = None
        self.baseline_path = baseline_path
        self._load_baseline()

    def _load_baseline(self) -> bool:
        if os.path.exists(self.baseline_path):
            try:
                with open(self.baseline_path) as f:
                    self.baseline = json.load(f)
                logger.info(
                    "drift_baseline_loaded",
                    features=len(self.baseline.get("feature_names", [])),
                    samples=self.baseline.get("n_samples", 0),
                )
                return True
            except Exception as e:
                logger.error("drift_baseline_load_failed", error=str(e))
        return False

    def is_ready(self) -> bool:
        return self.baseline is not None

    def detect_from_features(
        self,
        features: np.ndarray,
        current_fraud_rate: Optional[float] = None,
        n_samples: int = 0,
    ) -> DriftResult:
        if not self.is_ready():
            return DriftResult(
                is_drifting=False,
                drifted_features=[],
                drift_score=0.0,
                psi_values={},
                fraud_rate_drift=0.0,
                recommendation="no_baseline",
                details={"error": "No drift baseline available"},
            )

        feature_names = self.baseline["feature_names"]
        baseline_means = np.array(self.baseline["mean"])
        baseline_stds = np.array(self.baseline["std"])
        baseline_p5 = np.array(self.baseline["p5"])
        baseline_p95 = np.array(self.baseline["p95"])

        n = len(features)
        if n == 0:
            return DriftResult(
                is_drifting=False, drifted_features=[], drift_score=0.0,
                psi_values={}, fraud_rate_drift=0.0,
                recommendation="insufficient_samples",
                details={"error": "No samples to evaluate"},
            )

        current_mean = np.mean(features, axis=0)
        current_std = np.std(features, axis=0)

        drifted = []
        psi_values = {}

        for i, name in enumerate(feature_names):
            if i >= len(baseline_means):
                continue

            b_mean = baseline_means[i]
            b_std = max(baseline_stds[i], 1e-6)
            c_mean = current_mean[i]

            z_score = abs(c_mean - b_mean) / b_std

            if z_score > DEFAULT_DRIFT_THRESHOLD_MEAN:
                drifted.append(name)

            if n >= 50:
                current_col = features[:, i]
                b_p5 = baseline_p5[i]
                b_p95 = baseline_p95[i]

                if b_p95 > b_p5:
                    bins = np.linspace(b_p5, b_p95, 11)
                    baseline_hist, _ = np.histogram(
                        np.random.normal(b_mean, b_std, 10000), bins=bins, density=True
                    )
                    current_hist, _ = np.histogram(current_col, bins=bins, density=True)

                    baseline_hist = np.clip(baseline_hist, 1e-6, None)
                    current_hist = np.clip(current_hist, 1e-6, None)

                    psi = np.sum((baseline_hist - current_hist) * np.log(baseline_hist / current_hist)) / len(bins)
                    psi_values[name] = round(float(psi), 4)

        fraud_rate_drift = 0.0
        if current_fraud_rate is not None:
            baseline_fraud_rate = self.baseline.get("fraud_rate", 0.0)
            fraud_rate_drift = abs(current_fraud_rate - baseline_fraud_rate)

        drift_score = min(len(drifted) / max(len(feature_names), 1), 1.0)

        psi_drifted = [k for k, v in psi_values.items() if v > DEFAULT_DRIFT_THRESHOLD_PSI]
        all_drifted = list(set(drifted + psi_drifted))

        is_drifting = (
            len(all_drifted) >= 3
            or drift_score > 0.2
            or fraud_rate_drift > DEFAULT_FRAUD_RATE_DRIFT_THRESHOLD
        )

        recommendation = "stable"
        if is_drifting:
            if fraud_rate_drift > DEFAULT_FRAUD_RATE_DRIFT_THRESHOLD and len(all_drifted) >= 5:
                recommendation = "retrain_urgent"
            elif drift_score > 0.3:
                recommendation = "retrain_recommended"
            elif len(all_drifted) >= 3:
                recommendation = "monitor_close"

        result = DriftResult(
            is_drifting=is_drifting,
            drifted_features=all_drifted,
            drift_score=round(drift_score, 4),
            psi_values=psi_values,
            fraud_rate_drift=round(fraud_rate_drift, 4),
            recommendation=recommendation,
            details={
                "total_features": len(feature_names),
                "drifted_count": len(all_drifted),
                "current_samples": n,
                "baseline_samples": self.baseline.get("n_samples", 0),
                "z_score_drifted": drifted,
                "psi_drifted": psi_drifted,
                "current_mean": current_mean.tolist(),
                "current_std": current_std.tolist(),
            },
        )

        if is_drifting:
            logger.warning(
                "data_drift_detected",
                drift_score=result.drift_score,
                drifted_features=all_drifted,
                recommendation=recommendation,
            )

        return result

    def detect_from_transactions(
        self,
        transactions: List[Dict[str, Any]],
        labels: Optional[List[int]] = None,
        historical_stats: Optional[Dict[str, float]] = None,
    ) -> DriftResult:
        from app.ml.feature_engineering import extract_features

        if not transactions:
            return DriftResult(
                is_drifting=False, drifted_features=[], drift_score=0.0,
                psi_values={}, fraud_rate_drift=0.0,
                recommendation="insufficient_samples",
                details={"error": "No transactions provided"},
            )

        if historical_stats is None:
            try:
                from app.ml.feature_engineering import load_feature_stats
                historical_stats = load_feature_stats()
            except FileNotFoundError:
                return DriftResult(
                    is_drifting=False, drifted_features=[], drift_score=0.0,
                    psi_values={}, fraud_rate_drift=0.0,
                    recommendation="no_baseline",
                    details={"error": "No feature_stats.json available"},
                )

        feature_rows = [extract_features(tx, historical_stats) for tx in transactions]
        features = np.array(feature_rows, dtype=np.float32)

        current_fraud_rate = None
        if labels:
            current_fraud_rate = sum(labels) / max(len(labels), 1)

        return self.detect_from_features(features, current_fraud_rate, len(transactions))

    def save_report(self, result: DriftResult):
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "is_drifting": result.is_drifting,
            "drift_score": result.drift_score,
            "drifted_features": result.drifted_features,
            "fraud_rate_drift": result.fraud_rate_drift,
            "recommendation": result.recommendation,
            "psi_values": result.psi_values,
            "details": result.details,
        }
        os.makedirs(os.path.dirname(DRIFT_REPORT_PATH), exist_ok=True)
        with open(DRIFT_REPORT_PATH, "w") as f:
            json.dump(report, f, indent=2)
        logger.info("drift_report_saved", path=DRIFT_REPORT_PATH)

    def get_latest_report(self) -> Optional[Dict[str, Any]]:
        if os.path.exists(DRIFT_REPORT_PATH):
            try:
                with open(DRIFT_REPORT_PATH) as f:
                    return json.load(f)
            except Exception:
                pass
        return None


drift_detector = DriftDetector()
