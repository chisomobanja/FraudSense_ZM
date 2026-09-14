import os
import json
from datetime import datetime
from typing import Dict, Any
from app.ml.fraud_classifier import fraud_classifier
from app.ml.anomaly_detector import anomaly_detector
from app.ml.behavioral_model import behavioral_model
from app.ml.graph_analyzer import graph_analyzer
from app.ml.enhanced_classifier import enhanced_classifier
from app.ml.autoencoder_detector import autoencoder_detector
from app.ml.advanced_graph_analyzer import advanced_graph_analyzer
from app.ml.knowledge_graph import knowledge_graph
from app.ml.drift_detector import drift_detector
from app.ml.ab_testing import ab_testing
from app.ml.model_versioning import rotate_snapshots
from app.config import settings
import structlog

logger = structlog.get_logger()

METRICS_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "metrics.json")
MODEL_VERSION = "2.0.0"


class ModelManager:
    def __init__(self):
        self.metrics: Dict[str, Any] = {}
        self.model_version = MODEL_VERSION
        self.loaded_at: str = None
        self.last_updated_on_disk: str = None

    def load_all(self) -> bool:
        self._load_metrics()
        manifest = self.metrics.get("manifest", {})
        
        clf_name = manifest.get("fraud_classifier", "fraud_classifier.pkl")
        ano_name = manifest.get("anomaly_detector", "anomaly_detector.pkl")
        beh_name = manifest.get("behavioral_model", "behavioral_model.pkl")

        required = {}
        required["fraud_classifier"] = fraud_classifier.load(os.path.join(os.path.dirname(METRICS_PATH), clf_name))
        if not required["fraud_classifier"]:
            logger.warning("fraud_classifier not found")
        required["anomaly_detector"] = anomaly_detector.load(os.path.join(os.path.dirname(METRICS_PATH), ano_name))
        if not required["anomaly_detector"]:
            logger.warning("anomaly_detector not found")

        required["behavioral_model"] = behavioral_model.load(os.path.join(os.path.dirname(METRICS_PATH), beh_name))
        required["graph_analyzer"] = graph_analyzer.load()
        if settings.LOAD_OPTIONAL_ML_ON_STARTUP:
            enhanced_classifier.load()
            autoencoder_detector.load()
            advanced_graph_analyzer.load()
            knowledge_graph.load()
        else:
            logger.info(
                "optional_ml_startup_skipped",
                models=[
                    "enhanced_classifier",
                    "autoencoder_detector",
                    "advanced_graph_analyzer",
                    "knowledge_graph",
                ],
            )

        self.loaded_at = datetime.utcnow().isoformat()
        self.last_updated_on_disk = self.metrics.get("last_updated")
        missing = [name for name, loaded in required.items() if not loaded]
        if missing:
            logger.error("critical_models_not_loaded", missing=missing)
        return not missing

    def check_for_updates(self):
        if not os.path.exists(METRICS_PATH):
            return

        try:
            with open(METRICS_PATH) as f:
                new_metrics = json.load(f)
                new_update_time = new_metrics.get("last_updated")
                
                if new_update_time and new_update_time != self.last_updated_on_disk:
                    logger.info("new_models_detected_on_disk", last_updated=new_update_time)
                    self.load_all()

            drift_detector._load_baseline()
            ab_testing._load_config()
            result = ab_testing.evaluate_and_promote()
            if result:
                logger.info("ab_test_evaluation", result=result)
        except Exception as e:
            logger.error("check_for_updates_failed", error=str(e))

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
            "version_tag": self.metrics.get("version_tag", "unknown"),
            "training_summary": {
                "training_mode": self.metrics.get("training_mode", "real_data_only"),
                "trained_on": self.metrics.get("trained_on", 0),
                "real_samples": self.metrics.get("real_samples", 0),
                "real_fraud_count": self.metrics.get("real_fraud_count", 0),
                "real_legit_count": self.metrics.get("real_legit_count", 0),
                "synthetic_fraud_count": self.metrics.get("synthetic_fraud_count", 0),
                "synthetic_legit_count": self.metrics.get("synthetic_legit_count", 0),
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
            "enhanced_classifier": {
                "is_loaded": enhanced_classifier.is_loaded,
                "models_available": {
                    "random_forest": enhanced_classifier.random_forest is not None,
                    "lightgbm": enhanced_classifier.lightgbm is not None,
                    "neural_network": enhanced_classifier.neural_network is not None,
                },
            },
            "autoencoder_detector": {
                "is_loaded": autoencoder_detector.is_loaded,
            },
            "advanced_graph_analyzer": {
                "is_loaded": advanced_graph_analyzer.is_loaded,
                "node_count": advanced_graph_analyzer.graph.number_of_nodes(),
                "edge_count": advanced_graph_analyzer.graph.number_of_edges(),
                "communities": len(set(advanced_graph_analyzer.communities.values())) if advanced_graph_analyzer.communities else 0,
            },
            "knowledge_graph": {
                "is_loaded": knowledge_graph.is_loaded,
                "nodes": len(knowledge_graph.nodes),
                "edges": len(knowledge_graph.edges),
            },
            "data_drift": {
                "is_ready": drift_detector.is_ready(),
                "latest_report": drift_detector.get_latest_report(),
            },
            "ab_testing": {
                "is_enabled": ab_testing.is_enabled(),
                "performance": ab_testing.get_performance_summary(),
            },
        }

    def get_readiness(self) -> Dict[str, Any]:
        return {
            "fraud_classifier": fraud_classifier.is_loaded,
            "anomaly_detector": anomaly_detector.is_loaded,
            "behavioral_model": behavioral_model.is_loaded,
            "graph_analyzer": graph_analyzer.is_loaded,
            "enhanced_classifier": enhanced_classifier.is_loaded,
            "autoencoder_detector": autoencoder_detector.is_loaded,
            "advanced_graph_analyzer": advanced_graph_analyzer.is_loaded,
            "knowledge_graph": knowledge_graph.is_loaded,
        }

    def get_missing_critical_models(self) -> list[str]:
        readiness = self.get_readiness()
        return [
            name for name in ("fraud_classifier", "anomaly_detector", "behavioral_model", "graph_analyzer")
            if not readiness.get(name)
        ]

    def are_critical_models_ready(self) -> bool:
        return not self.get_missing_critical_models()

    def validate_critical_readiness(self) -> None:
        if not settings.is_strict_fraud_scoring:
            return

        missing = self.get_missing_critical_models()
        if missing:
            raise RuntimeError(f"critical_models_not_loaded: {', '.join(missing)}")


model_manager = ModelManager()
