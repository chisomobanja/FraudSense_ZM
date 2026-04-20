import os
import json
from datetime import datetime
from typing import Dict, Any
from app.ml.fraud_classifier import fraud_classifier
from app.ml.anomaly_detector import anomaly_detector
from app.ml.behavioral_model import behavioral_model
from app.ml.graph_analyzer import graph_analyzer
import structlog

logger = structlog.get_logger()

METRICS_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "metrics.json")
MODEL_VERSION = "1.0.0"


class ModelManager:
    def __init__(self):
        self.metrics: Dict[str, Any] = {}
        self.model_version = MODEL_VERSION
        self.loaded_at: str = None

    def load_all(self) -> bool:
        success = True
        if not fraud_classifier.load():
            logger.warning("fraud_classifier not found — will use defaults until trained")
            success = False
        if not anomaly_detector.load():
            logger.warning("anomaly_detector not found")
            success = False
        behavioral_model.load()
        graph_analyzer.load()

        self.loaded_at = datetime.utcnow().isoformat()
        self._load_metrics()
        return success

    def _load_metrics(self):
        if os.path.exists(METRICS_PATH):
            try:
                with open(METRICS_PATH) as f:
                    self.metrics = json.load(f)
            except Exception:
                pass

    def save_metrics(self, metrics: Dict[str, Any]):
        self.metrics = metrics
        os.makedirs(os.path.dirname(METRICS_PATH), exist_ok=True)
        with open(METRICS_PATH, "w") as f:
            json.dump(metrics, f, indent=2)

    def get_performance(self) -> Dict[str, Any]:
        return {
            "model_version": self.model_version,
            "loaded_at": self.loaded_at,
            "training_summary": {
                "trained_on": self.metrics.get("trained_on", 0),
                "fraud_rate": self.metrics.get("fraud_rate", 0),
                "community_samples": self.metrics.get("community_samples", 0),
                "community_reports_used": self.metrics.get("community_reports_used", 0),
            },
            "fraud_classifier": {
                "is_loaded": fraud_classifier.is_loaded,
                "metrics": self.metrics.get("fraud_classifier", {}),
                "feature_importance": fraud_classifier.get_feature_importance(),
            },
            "anomaly_detector": {
                "is_loaded": anomaly_detector.is_loaded,
                "metrics": self.metrics.get("anomaly_detector", {}),
            },
            "behavioral_model": {
                "is_loaded": behavioral_model.is_loaded,
            },
            "graph_analyzer": {
                "is_loaded": graph_analyzer.is_loaded,
                "node_count": graph_analyzer.graph.number_of_nodes(),
                "edge_count": graph_analyzer.graph.number_of_edges(),
            },
        }


model_manager = ModelManager()
