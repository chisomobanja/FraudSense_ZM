import time
from dataclasses import dataclass
from typing import Any, Dict, List, Protocol, Sequence, Tuple

from app.config import settings
from app.models.transaction import RiskLevel


class FeatureExtractor(Protocol):
    def __call__(self, transaction: Dict[str, Any]) -> Any:
        ...


class ClassifierModel(Protocol):
    def predict(self, transaction: Dict[str, Any]) -> Tuple[float, List[str]]:
        ...


class FeatureScoringModel(Protocol):
    def predict(self, features: Any) -> float:
        ...


class BehavioralScoringModel(Protocol):
    def score(self, features: Any) -> float:
        ...


class VelocityChecker(Protocol):
    async def check(self, account: str, amount: float, timestamp: float) -> Tuple[float, List[str]]:
        ...


class GraphScorer(Protocol):
    def score_account(self, account: str) -> Tuple[float, List[str]]:
        ...

    def add_transaction(self, sender: str, receiver: str, amount: float, tx_id: str) -> None:
        ...


@dataclass(frozen=True)
class ScoreWeights:
    classifier: float = 0.35
    anomaly: float = 0.15
    velocity: float = 0.10
    behavioral: float = 0.10
    graph: float = 0.10
    autoencoder: float = 0.10
    advanced_graph: float = 0.10

    @classmethod
    def from_settings(cls) -> "ScoreWeights":
        weights = settings.score_weights
        return cls(
            classifier=weights.get("classifier", 0.35),
            anomaly=weights.get("anomaly", 0.15),
            velocity=weights.get("velocity", 0.10),
            behavioral=weights.get("behavioral", 0.10),
            graph=weights.get("graph", 0.10),
            autoencoder=weights.get("autoencoder", 0.10),
            advanced_graph=weights.get("advanced_graph", 0.10),
        )


@dataclass(frozen=True)
class RiskPolicy:
    critical_threshold: float = 0.85
    high_threshold: float = 0.75
    medium_threshold: float = 0.45

    @classmethod
    def from_settings(cls) -> "RiskPolicy":
        return cls(
            critical_threshold=settings.RISK_THRESHOLD_CRITICAL,
            high_threshold=settings.RISK_THRESHOLD_HIGH,
            medium_threshold=settings.RISK_THRESHOLD_MEDIUM,
        )

    def compute_risk_level(self, score: float) -> RiskLevel:
        if score >= self.critical_threshold:
            return RiskLevel.CRITICAL
        if score >= self.high_threshold:
            return RiskLevel.HIGH
        if score >= self.medium_threshold:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW

    def recommended_action(self, risk_level: RiskLevel) -> str:
        return {
            RiskLevel.CRITICAL: "BLOCK - Immediate decline and flag for investigation",
            RiskLevel.HIGH: "REVIEW - Hold transaction, alert analyst",
            RiskLevel.MEDIUM: "MONITOR - Approve with enhanced monitoring",
            RiskLevel.LOW: "APPROVE - Low risk, proceed normally",
        }[risk_level]


@dataclass(frozen=True)
class FraudScoringDependencies:
    feature_extractor: FeatureExtractor
    classifier: ClassifierModel
    anomaly_detector: FeatureScoringModel
    behavioral_model: BehavioralScoringModel
    velocity_checker: VelocityChecker
    graph_scorer: GraphScorer


class FraudScoringService:
    def __init__(
        self,
        dependencies: FraudScoringDependencies,
        *,
        risk_policy: RiskPolicy | None = None,
        weights: ScoreWeights | None = None,
        model_version: str = "1.0.0",
    ):
        self._dependencies = dependencies
        self._risk_policy = risk_policy or RiskPolicy()
        self._weights = weights or ScoreWeights()
        self._model_version = model_version

    async def score_transaction(self, transaction: Dict[str, Any]) -> Dict[str, Any]:
        self._ensure_ready()
        start = time.time()

        features = self._dependencies.feature_extractor(transaction)
        classifier_score, classifier_reasons = self._dependencies.classifier.predict(transaction)
        anomaly_score = self._dependencies.anomaly_detector.predict(features)
        behavioral_score = self._dependencies.behavioral_model.score(features)
        if hasattr(self._dependencies.velocity_checker, "check_transaction"):
            velocity_score, velocity_reasons = await self._dependencies.velocity_checker.check_transaction(
                transaction, timestamp=time.time()
            )
        else:
            velocity_score, velocity_reasons = await self._dependencies.velocity_checker.check(
                account=transaction.get("sender_account", ""),
                amount=float(transaction.get("amount", 0)),
                timestamp=time.time(),
            )
        graph_score, graph_reasons = self._dependencies.graph_scorer.score_account(
            transaction.get("sender_account", "")
        )

        autoencoder_score = self._compute_autoencoder_score(features)
        advanced_graph_score, advanced_graph_reasons = self._compute_advanced_graph_score(
            transaction.get("sender_account", "")
        )

        combined_score = min(
            classifier_score * self._weights.classifier
            + anomaly_score * self._weights.anomaly
            + velocity_score * self._weights.velocity
            + behavioral_score * self._weights.behavioral
            + graph_score * self._weights.graph
            + autoencoder_score * self._weights.autoencoder
            + advanced_graph_score * self._weights.advanced_graph,
            1.0,
        )

        # A weighted average over seven detectors can never reach the HIGH threshold on
        # the strength of one detector alone (classifier weight is 0.35), so a
        # transaction the classifier flags at its tuned operational threshold would
        # otherwise be approved as MEDIUM. Honour the classifier's own decision.
        tuned_threshold = getattr(self._dependencies.classifier, "decision_threshold", None)
        if (
            tuned_threshold is not None
            and tuned_threshold >= 0.5
            and classifier_score >= tuned_threshold
            and combined_score < self._risk_policy.high_threshold
        ):
            combined_score = self._risk_policy.high_threshold
            classifier_reasons = [
                f"Classifier exceeded tuned operational threshold ({tuned_threshold:.4f})",
                *classifier_reasons,
            ]

        community_reasons: List[str] = []
        combined_score = self._apply_community_adjustments(
            combined_score,
            transaction.get("_community_flags") or {},
            community_reasons,
        )

        gap_reasons: List[str] = []
        combined_score = self._apply_gap_adjustments(
            combined_score,
            transaction.get("_gap_flags") or {},
            gap_reasons,
        )

        all_reasons = self._build_reasons(
            community_reasons=community_reasons,
            gap_reasons=gap_reasons,
            classifier_score=classifier_score,
            classifier_reasons=classifier_reasons,
            velocity_reasons=velocity_reasons,
            graph_reasons=graph_reasons,
            anomaly_score=anomaly_score,
            behavioral_score=behavioral_score,
            autoencoder_score=autoencoder_score,
            advanced_graph_score=advanced_graph_score,
            advanced_graph_reasons=advanced_graph_reasons,
        )

        risk_level = self._risk_policy.compute_risk_level(combined_score)
        processing_time = int((time.time() - start) * 1000)

        self._dependencies.graph_scorer.add_transaction(
            sender=transaction.get("sender_account", ""),
            receiver=transaction.get("receiver_account", ""),
            amount=float(transaction.get("amount", 0)),
            tx_id=transaction.get("id", "unknown"),
        )

        return {
            "fraud_score": round(combined_score, 4),
            "anomaly_score": round(anomaly_score, 4),
            "velocity_score": round(velocity_score, 4),
            "classifier_score": round(classifier_score, 4),
            "behavioral_score": round(behavioral_score, 4),
            "graph_score": round(graph_score, 4),
            "autoencoder_score": round(autoencoder_score, 4),
            "advanced_graph_score": round(advanced_graph_score, 4),
            "risk_level": risk_level,
            "fraud_reasons": all_reasons or ["No specific flags detected"],
            "processing_time_ms": processing_time,
            "recommended_action": self._risk_policy.recommended_action(risk_level),
            "model_version": self._model_version,
        }

    def _ensure_ready(self) -> None:
        if not settings.is_strict_fraud_scoring:
            return

        missing = []
        if not getattr(self._dependencies.classifier, "is_loaded", False):
            missing.append("fraud_classifier")
        if not getattr(self._dependencies.anomaly_detector, "is_loaded", False):
            missing.append("anomaly_detector")
        if not getattr(self._dependencies.behavioral_model, "is_loaded", False):
            missing.append("behavioral_model")
        if not getattr(self._dependencies.velocity_checker, "rules", None):
            missing.append("velocity_engine")
        if not getattr(self._dependencies.graph_scorer, "is_loaded", False):
            missing.append("graph_analyzer")

        if missing:
            raise RuntimeError(f"critical_fraud_components_missing: {', '.join(missing)}")

    def _compute_autoencoder_score(self, features: Any) -> float:
        try:
            from app.ml.autoencoder_detector import autoencoder_detector
            return autoencoder_detector.predict(features)
        except Exception:
            return 0.0

    def _compute_advanced_graph_score(self, account: str) -> Tuple[float, List[str]]:
        try:
            from app.ml.advanced_graph_analyzer import advanced_graph_analyzer
            return advanced_graph_analyzer.score_account_advanced(account)
        except Exception:
            return 0.0, []

    def _apply_community_adjustments(
        self,
        combined_score: float,
        community_flags: Dict[str, Any],
        community_reasons: List[str],
    ) -> float:
        if not community_flags.get("is_flagged"):
            return combined_score

        boost = float(community_flags.get("boost", 0.0))
        floor = float(community_flags.get("floor", 0.0))
        community_reasons.extend(community_flags.get("reasons", []))
        return max(min(combined_score + boost, 1.0), floor)

    def _apply_gap_adjustments(
        self,
        combined_score: float,
        gap_flags: Dict[str, Any],
        gap_reasons: List[str],
    ) -> float:
        if not gap_flags:
            return combined_score
        for detector_name, result in gap_flags.items():
            score = float(result.get("score", 0.0))
            boost = float(result.get("boost", 0.0))
            floor = float(result.get("floor", 0.0))
            reasons = result.get("reasons", [])
            if score > 0 and reasons:
                gap_reasons.extend(reasons)
                adjusted = combined_score + boost
                if floor > 0:
                    adjusted = max(adjusted, floor)
                combined_score = min(adjusted, 1.0)
        return combined_score

    def _build_reasons(
        self,
        *,
        community_reasons: Sequence[str],
        gap_reasons: Sequence[str] = [],
        classifier_score: float,
        classifier_reasons: Sequence[str],
        velocity_reasons: Sequence[str],
        graph_reasons: Sequence[str],
        anomaly_score: float,
        behavioral_score: float,
        autoencoder_score: float = 0.0,
        advanced_graph_score: float = 0.0,
        advanced_graph_reasons: Sequence[str] = None,
    ) -> List[str]:
        reasons: List[str] = []
        if community_reasons:
            reasons.extend(community_reasons)
        if gap_reasons:
            reasons.extend(gap_reasons)
        if classifier_score > 0.5:
            reasons.extend(classifier_reasons)
        if velocity_reasons:
            reasons.extend(velocity_reasons)
        if graph_reasons:
            reasons.extend(graph_reasons)
        if anomaly_score > 0.7:
            reasons.append(f"Statistical anomaly detected (score: {anomaly_score:.2f})")
        if behavioral_score > 0.7:
            reasons.append("Behavioral pattern deviation - possible account takeover")
        if autoencoder_score > 0.7:
            reasons.append(f"Autoencoder reconstruction anomaly (score: {autoencoder_score:.2f})")
        if advanced_graph_score > 0.6 and advanced_graph_reasons:
            reasons.extend(advanced_graph_reasons[:2])
        return reasons
