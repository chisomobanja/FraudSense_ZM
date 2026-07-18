import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import String, DateTime, Float, Enum, ForeignKey, Text, JSON, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class AlertStatus(str, PyEnum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    RESOLVED_FRAUD = "resolved_fraud"
    RESOLVED_FALSE_POSITIVE = "resolved_false_positive"
    ESCALATED = "escalated"


class AlertType(str, PyEnum):
    HIGH_RISK_TRANSACTION = "high_risk_transaction"
    VELOCITY_BREACH = "velocity_breach"
    ANOMALY_DETECTED = "anomaly_detected"
    ACCOUNT_TAKEOVER = "account_takeover"
    FRAUD_RING = "fraud_ring"
    UNUSUAL_LOCATION = "unusual_location"
    DEVICE_MISMATCH = "device_mismatch"
    LARGE_TRANSACTION = "large_transaction"


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    transaction_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("transactions.id"), nullable=True)
    case_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("cases.id"), nullable=True)
    tenant_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    technique_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("fraud_techniques.id"), nullable=True)

    alert_type: Mapped[AlertType] = mapped_column(Enum(AlertType, values_callable=lambda x: [e.value for e in x]), nullable=False)
    status: Mapped[AlertStatus] = mapped_column(Enum(AlertStatus, values_callable=lambda x: [e.value for e in x]), default=AlertStatus.OPEN)
    fraud_score: Mapped[float] = mapped_column(Float, nullable=False)
    priority: Mapped[int] = mapped_column(default=3)  # 1=critical, 2=high, 3=medium, 4=low
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    alert_metadata: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)

    resolved_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    transaction: Mapped["Transaction"] = relationship("Transaction", back_populates="alerts")
    case: Mapped["Case"] = relationship("Case", back_populates="alerts")
