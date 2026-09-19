from pydantic import ConfigDict
from pydantic_settings import BaseSettings
from typing import List, Optional


INSECURE_SECRET_KEYS = {
    "supersecretkey_change_in_production",
    "supersecretkey_change_in_production_please",
}

INSECURE_NEO4J_PASSWORDS = {
    "password",
    "neo4j",
    "changeme",
}


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

    APP_NAME: str = "FraudSense Labs"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "sqlite+aiosqlite:///./fraudsense_dev.db"
    DATABASE_SYNC_URL: Optional[str] = None

    REDIS_URL: Optional[str] = None

    SECRET_KEY: str = "supersecretkey_change_in_production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:80,https://*.azurestaticapps.net"
    ALLOWED_HOSTS: str = "localhost,127.0.0.1"
    TRUSTED_PROXY_IPS: str = "*"

    ML_MODELS_PATH: str = "ml_models"
    UPLOADS_DIR: str = "/tmp/fraudsense_uploads"

    # Startup policy
    RUN_DB_BOOTSTRAP: Optional[bool] = None
    RUN_DEMO_SEED_ON_STARTUP: Optional[bool] = None
    RUN_TECHNIQUE_SEED_ON_STARTUP: Optional[bool] = None
    RUN_MODEL_TRAINING_ON_STARTUP: Optional[bool] = None
    LOAD_OPTIONAL_ML_ON_STARTUP: bool = False

    # API surface controls
    EXPOSE_API_DOCS: Optional[bool] = None

    # Billing
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""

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

    # Accounts an analyst confirmed as fraudulent (Entity.is_flagged)
    FLAGGED_ACCOUNT_BOOST: float = 0.40
    FLAGGED_ACCOUNT_FLOOR: float = 0.76

    # Gap detector scores (applied as boost after weighted ensemble)
    GAP_DETECTOR_IMPOSSIBLE_TRAVEL_BOOST: float = 0.35
    GAP_DETECTOR_CASH_OUT_BOOST: float = 0.30
    GAP_DETECTOR_MERCHANT_COLLUSION_BOOST: float = 0.30
    GAP_DETECTOR_TEMPORAL_PATTERN_BOOST: float = 0.25
    GAP_DETECTOR_SIM_SWAP_BOOST: float = 0.35
    GAP_DETECTOR_BULK_SIM_BOOST: float = 0.25
    GAP_DETECTOR_USSD_BOOST: float = 0.25
    GAP_DETECTOR_CROSS_BORDER_BOOST: float = 0.30
    # Physically impossible travel means a cloned/hijacked session: hold for review
    # (0.35 boost alone only reached MEDIUM, i.e. approve-with-monitoring).
    GAP_DETECTOR_IMPOSSIBLE_TRAVEL_FLOOR: float = 0.76
    GAP_DETECTOR_CASH_OUT_FLOOR: float = 0.0
    GAP_DETECTOR_MERCHANT_COLLUSION_FLOOR: float = 0.0
    GAP_DETECTOR_TEMPORAL_PATTERN_FLOOR: float = 0.0
    GAP_DETECTOR_SIM_SWAP_FLOOR: float = 0.0
    GAP_DETECTOR_BULK_SIM_FLOOR: float = 0.0
    GAP_DETECTOR_USSD_FLOOR: float = 0.0
    GAP_DETECTOR_CROSS_BORDER_FLOOR: float = 0.0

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

    # Firebase phone-OTP verification (borrower phone-ownership proof). Disabled
    # by default -- scoped/stubbed pending a Firebase project being provisioned.
    # FIREBASE_SERVICE_ACCOUNT_JSON may be either a path to a service-account
    # JSON file, or the raw JSON content itself (useful for container secrets).
    FIREBASE_PHONE_VERIFICATION_ENABLED: bool = False
    FIREBASE_SERVICE_ACCOUNT_JSON: str = ""

    # Deep-search (name + phone + photo) job. SpiderFoot is an internal-only
    # sidecar container -- see docker-compose.prod.yml. Photo matching is
    # fully self-hosted (perceptual hashing), no external API/key involved.
    SPIDERFOOT_BASE_URL: str = "http://spiderfoot:5001"
    SPIDERFOOT_USE_CASE: str = "footprint"
    SPIDERFOOT_MAX_WAIT_SECONDS: int = 180
    SPIDERFOOT_POLL_INTERVAL_SECONDS: int = 5
    DEEP_SEARCH_RATE_LIMIT: str = "5/hour"
    PHOTO_SIMILARITY_MAX_DISTANCE: int = 8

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
    def allowed_hosts_list(self) -> List[str]:
        hosts = [host.strip() for host in self.ALLOWED_HOSTS.split(",") if host.strip()]
        if self.ENVIRONMENT.lower() != "production":
            hosts.extend(["test", "testserver"])
        return list(dict.fromkeys(hosts))

    @property
    def trusted_proxy_ips_list(self) -> List[str]:
        return [ip.strip() for ip in self.TRUSTED_PROXY_IPS.split(",") if ip.strip()]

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

    @property
    def is_strict_fraud_scoring(self) -> bool:
        if self.ENVIRONMENT.lower() == "development":
            return bool(self.STRICT_FRAUD_SCORING)
        return True if self.STRICT_FRAUD_SCORING is None else bool(self.STRICT_FRAUD_SCORING)

    @property
    def should_bootstrap_db(self) -> bool:
        return self.ENVIRONMENT.lower() == "development" if self.RUN_DB_BOOTSTRAP is None else bool(self.RUN_DB_BOOTSTRAP)

    @property
    def should_create_schema_at_startup(self) -> bool:
        # In production, Alembic owns schema evolution. Startup-time create_all is
        # limited to local SQLite/dev workflows to avoid drift and enum conflicts.
        return self.should_bootstrap_db and self.DATABASE_URL.startswith("sqlite")

    @property
    def should_seed_demo_data(self) -> bool:
        return self.ENVIRONMENT.lower() == "development" if self.RUN_DEMO_SEED_ON_STARTUP is None else bool(self.RUN_DEMO_SEED_ON_STARTUP)

    @property
    def should_seed_techniques(self) -> bool:
        return True if self.RUN_TECHNIQUE_SEED_ON_STARTUP is None else bool(self.RUN_TECHNIQUE_SEED_ON_STARTUP)

    @property
    def should_train_models_on_startup(self) -> bool:
        return self.ENVIRONMENT.lower() == "development" if self.RUN_MODEL_TRAINING_ON_STARTUP is None else bool(self.RUN_MODEL_TRAINING_ON_STARTUP)

    @property
    def expose_api_docs(self) -> bool:
        return self.ENVIRONMENT.lower() != "production" if self.EXPOSE_API_DOCS is None else bool(self.EXPOSE_API_DOCS)

    @property
    def is_billing_configured(self) -> bool:
        return bool(self.STRIPE_SECRET_KEY and self.STRIPE_WEBHOOK_SECRET)


settings = Settings()

if settings.ENVIRONMENT == "production":
    if settings.SECRET_KEY in INSECURE_SECRET_KEYS:
        raise ValueError("SECRET_KEY must be set to a strong unique value in production")
    if "*" in settings.cors_origins_list:
        raise ValueError("CORS_ORIGINS must not contain '*' in production")
    if settings.DATABASE_URL.startswith("sqlite"):
        raise ValueError("DATABASE_URL must use PostgreSQL or another production-grade database in production")
    if not settings.REDIS_URL:
        raise ValueError("REDIS_URL must be set in production")
    if "*" in settings.allowed_hosts_list:
        raise ValueError("ALLOWED_HOSTS must not contain '*' in production")
    if settings.NEO4J_PASSWORD in INSECURE_NEO4J_PASSWORDS:
        raise ValueError("NEO4J_PASSWORD must be changed from the default in production")
    if settings.should_seed_demo_data:
        raise ValueError("RUN_DEMO_SEED_ON_STARTUP must be false in production")
    if settings.should_train_models_on_startup:
        raise ValueError("RUN_MODEL_TRAINING_ON_STARTUP must be false in production")
