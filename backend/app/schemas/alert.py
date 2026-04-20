from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime
from app.models.alert import AlertStatus, AlertType


class AlertRead(BaseModel):
    id: str
    transaction_id: Optional[str] = None
    case_id: Optional[str] = None
    alert_type: AlertType
    status: AlertStatus
    fraud_score: float
    priority: int
    title: str
    description: Optional[str] = None
    alert_metadata: Optional[Dict[str, Any]] = None
    resolved_by: Optional[str] = None
    resolution_note: Optional[str] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertResolve(BaseModel):
    status: AlertStatus
    resolution_note: Optional[str] = None
    is_fraud_confirmed: Optional[bool] = None
