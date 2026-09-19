from pydantic import BaseModel, Field
from typing import Optional, List, Any, Dict
from datetime import datetime
from app.models.transaction import TransactionStatus, RiskLevel


class TransactionCreate(BaseModel):
    amount: float = Field(..., gt=0)
    currency: str = "ZMW"
    sender_account: str
    receiver_account: str
    sender_name: Optional[str] = None
    receiver_name: Optional[str] = None
    merchant_category: Optional[str] = None
    payment_method: str = "mobile_money"
    provider: Optional[str] = None
    ip_address: Optional[str] = None
    device_fingerprint: Optional[str] = None
    location_country: Optional[str] = "ZM"
    location_city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_vpn: bool = False
    is_proxy: bool = False
    external_id: Optional[str] = None
    tenant_id: Optional[str] = None
    timestamp: Optional[float] = None


class TransactionScore(BaseModel):
    transaction_id: str
    fraud_score: float
    anomaly_score: float
    velocity_score: float
    risk_level: RiskLevel
    fraud_reasons: List[str]
    processing_time_ms: int
    recommended_action: str
    # Final disposition after Flora's hold/block decision (declined / under_review / approved).
    status: Optional[TransactionStatus] = None


class TransactionRead(BaseModel):
    id: str
    external_id: Optional[str] = None
    amount: float
    currency: str
    sender_account: str
    receiver_account: str
    sender_name: Optional[str] = None
    receiver_name: Optional[str] = None
    merchant_category: Optional[str] = None
    payment_method: str
    provider: Optional[str] = None
    ip_address: Optional[str] = None
    location_country: Optional[str] = None
    location_city: Optional[str] = None
    is_vpn: bool
    is_proxy: bool
    fraud_score: Optional[float] = None
    anomaly_score: Optional[float] = None
    velocity_score: Optional[float] = None
    risk_level: Optional[RiskLevel] = None
    fraud_reasons: Optional[List[str]] = None
    status: TransactionStatus
    is_fraud_confirmed: Optional[bool] = None
    processing_time_ms: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class BatchScoreRequest(BaseModel):
    transactions: List[TransactionCreate]


class BatchScoreResponse(BaseModel):
    results: List[TransactionScore]
    total: int
    high_risk_count: int
    processing_time_ms: int
