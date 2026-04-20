from pydantic_settings import BaseSettings
from typing import List
import os


class Settings(BaseSettings):
    APP_NAME: str = "FraudSense"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"

    DATABASE_URL: str = "postgresql+asyncpg://fraudsense:fraudsense_secret@localhost:5432/fraudsense"
    DATABASE_SYNC_URL: str = "postgresql://fraudsense:fraudsense_secret@localhost:5432/fraudsense"

    REDIS_URL: str = "redis://:redis_secret@localhost:6379/0"
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_TOPIC_TRANSACTIONS: str = "transactions"

    SECRET_KEY: str = "supersecretkey_change_in_production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:80,https://*.azurestaticapps.net"

    ML_MODELS_PATH: str = "/app/ml_models"

    FRAUD_SCORE_THRESHOLD_HIGH: float = 0.75
    FRAUD_SCORE_THRESHOLD_MEDIUM: float = 0.45

    VELOCITY_WINDOW_SECONDS: int = 120
    VELOCITY_MAX_TRANSACTIONS: int = 5

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",")]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
