from pydantic_settings import BaseSettings
from typing import List, Optional


INSECURE_SECRET_KEYS = {
    "supersecretkey_change_in_production",
    "supersecretkey_change_in_production_please",
}


class Settings(BaseSettings):
    APP_NAME: str = "FraudSense"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"

    DATABASE_URL: str = "sqlite+aiosqlite:///./fraudsense_dev.db"
    DATABASE_SYNC_URL: Optional[str] = None

    REDIS_URL: Optional[str] = None

    SECRET_KEY: str = "supersecretkey_change_in_production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:80,https://*.azurestaticapps.net"

    ML_MODELS_PATH: str = "/app/ml_models"

    # Fraud score thresholds for risk classification
    FRAUD_SCORE_THRESHOLD_HIGH: float = 0.75
    FRAUD_SCORE_THRESHOLD_MEDIUM: float = 0.45

    # Model fail-safe defaults (when models cannot load)
    # Set low so a broken pipeline doesn't falsely flag all traffic
    FRAUD_CLASSIFIER_FAIL_SCORE: float = 0.0
    ANOMALY_DETECTOR_FAIL_SCORE: float = 0.0
    BEHAVIORAL_MODEL_FAIL_SCORE: float = 0.0
    VELOCITY_ENGINE_FAIL_SCORE: float = 0.0
    GRAPH_ANALYZER_FAIL_SCORE: float = 0.0
    STRICT_FRAUD_SCORING: Optional[bool] = None

    # Scoring engine weights (must sum to 1.0)
    SCORE_WEIGHT_CLASSIFIER: float = 0.35
    SCORE_WEIGHT_ANOMALY: float = 0.15
    SCORE_WEIGHT_BEHAVIORAL: float = 0.10
    SCORE_WEIGHT_VELOCITY: float = 0.10
    SCORE_WEIGHT_GRAPH: float = 0.10
    SCORE_WEIGHT_AUTOENCODER: float = 0.10
    SCORE_WEIGHT_ADVANCED_GRAPH: float = 0.10

    # Risk level thresholds for final scoring
    RISK_THRESHOLD_CRITICAL: float = 0.85
    RISK_THRESHOLD_HIGH: float = 0.75
    RISK_THRESHOLD_MEDIUM: float = 0.45

    # Community intelligence scoring
    COMMUNITY_VERIFIED_MATCH_BOOST: float = 0.45
    COMMUNITY_VERIFIED_MATCH_FLOOR: float = 0.76

    # Gap detector scores (applied as boost after weighted ensemble)
    GAP_DETECTOR_IMPOSSIBLE_TRAVEL_BOOST: float = 0.35
    GAP_DETECTOR_CASH_OUT_BOOST: float = 0.30
    GAP_DETECTOR_MERCHANT_COLLUSION_BOOST: float = 0.30
    GAP_DETECTOR_TEMPORAL_PATTERN_BOOST: float = 0.25
    GAP_DETECTOR_IMPOSSIBLE_TRAVEL_FLOOR: float = 0.0
    GAP_DETECTOR_CASH_OUT_FLOOR: float = 0.0
    GAP_DETECTOR_MERCHANT_COLLUSION_FLOOR: float = 0.0
    GAP_DETECTOR_TEMPORAL_PATTERN_FLOOR: float = 0.0

    # Velocity engine rules (JSON string: [{"name": "...", "max_count": N, "window_sec": S, "score": 0.X, "reason": "..."}])
    VELOCITY_RULES: str = '[{"name": "5_in_2min", "max_count": 5, "window_sec": 120, "score": 0.9, "reason": "5+ transactions in 2 minutes"}, {"name": "10_in_10min", "max_count": 10, "window_sec": 600, "score": 0.7, "reason": "10+ transactions in 10 minutes"}, {"name": "3_large_in_1hr", "max_count": 3, "window_sec": 3600, "score": 0.8, "reason": "3+ large transactions in 1 hour", "amount_threshold": 5000}, {"name": "20_in_1hr", "max_count": 20, "window_sec": 3600, "score": 0.6, "reason": "20+ transactions in 1 hour"}, {"name": "50_in_24hr", "max_count": 50, "window_sec": 86400, "score": 0.5, "reason": "50+ transactions in 24 hours"}]'

    # Behavioral model parameters
    BEHAVIORAL_CONTAMINATION: float = 0.05

    # Anomaly detector parameters
    ANOMALY_CONTAMINATION: float = 0.05
    ANOMALY_N_ESTIMATORS: int = 200

    # XGBoost classifier parameters
    XGB_N_ESTIMATORS: int = 300
    XGB_MAX_DEPTH: int = 6
    XGB_LEARNING_RATE: float = 0.05
    XGB_SUBSAMPLE: float = 0.8
    XGB_COLSAMPLE_BYTREE: float = 0.8

    # Neo4j connection
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "password"

    # OSINT harvester settings
    OSINT_ENABLED: bool = False
    OSINT_CACHE_TTL_HOURS: int = 24

    # Advanced graph settings
    GRAPH_COMMUNITY_ALGORITHM: str = "louvain"
    GRAPH_EMBEDDING_DIMENSIONS: int = 64
    GRAPH_FRAUD_RING_MIN_SIZE: int = 3

    # Campaign detection
    CAMPAIGN_DETECTION_INTERVAL_MINUTES: int = 15
    CAMPAIGN_MIN_CONFIDENCE: float = 0.5

    # Lead intelligence external API keys
    HUNTER_IO_API_KEY: str = ""
    VIRUSTOTAL_API_KEY: str = ""
    ABUSEIPDB_API_KEY: str = ""
    HIBP_API_KEY: str = ""
    SHODAN_API_KEY: str = ""
    SCAMADVISER_API_KEY: str = ""

    # Lead intelligence thresholds
    LEAD_DOMAIN_AGE_CRITICAL_DAYS: int = 30
    LEAD_DOMAIN_AGE_WARNING_DAYS: int = 180
    LEAD_COMPANY_AGE_CRITICAL_DAYS: int = 90
    LEAD_SCAM_CONFIDENCE_THRESHOLD: float = 0.7

    # Autoencoder
    AUTOENCODER_FAIL_SCORE: float = 0.5

    # Ensemble weights for enhanced classifier (must sum to 1.0)
    ENSEMBLE_WEIGHT_RANDOM_FOREST: float = 0.20
    ENSEMBLE_WEIGHT_XGBOOST: float = 0.35
    ENSEMBLE_WEIGHT_LIGHTGBM: float = 0.30
    ENSEMBLE_WEIGHT_NEURAL_NETWORK: float = 0.15

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",")]

    @property
    def velocity_rules(self) -> list:
        import json
        return json.loads(self.VELOCITY_RULES)

    @property
    def score_weights(self) -> dict:
        return {
            "classifier": self.SCORE_WEIGHT_CLASSIFIER,
            "anomaly": self.SCORE_WEIGHT_ANOMALY,
            "behavioral": self.SCORE_WEIGHT_BEHAVIORAL,
            "velocity": self.SCORE_WEIGHT_VELOCITY,
            "graph": self.SCORE_WEIGHT_GRAPH,
            "autoencoder": self.SCORE_WEIGHT_AUTOENCODER,
            "advanced_graph": self.SCORE_WEIGHT_ADVANCED_GRAPH,
        }

    class Config:
        env_file = ".env"
        case_sensitive = True

    @property
    def is_strict_fraud_scoring(self) -> bool:
        if self.ENVIRONMENT.lower() == "development":
            return bool(self.STRICT_FRAUD_SCORING)
        return True if self.STRICT_FRAUD_SCORING is None else bool(self.STRICT_FRAUD_SCORING)


settings = Settings()

if settings.ENVIRONMENT == "production":
    if settings.SECRET_KEY in INSECURE_SECRET_KEYS:
        raise ValueError("SECRET_KEY must be set to a strong unique value in production")
    if "*" in settings.cors_origins_list:
        raise ValueError("CORS_ORIGINS must not contain '*' in production")
