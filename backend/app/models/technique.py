import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import String, DateTime, Float, Enum, ForeignKey, Text, JSON, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class TechniqueStatus(str, PyEnum):
    ACTIVE = "active"
    GAP = "gap"
    AVAILABLE = "available"


class FraudTactic(Base):
    __tablename__ = "fraud_tactics"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tactic_id: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    techniques: Mapped[list["FraudTechnique"]] = relationship("FraudTechnique", back_populates="tactic")


class FraudTechnique(Base):
    __tablename__ = "fraud_techniques"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    technique_id: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)
    tactic_id: Mapped[str] = mapped_column(String(36), ForeignKey("fraud_tactics.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[TechniqueStatus] = mapped_column(Enum(TechniqueStatus, values_callable=lambda x: [e.value for e in x]), default=TechniqueStatus.ACTIVE)
    detection_methods: Mapped[list | None] = mapped_column(JSON, nullable=True)
    indicators: Mapped[list | None] = mapped_column(JSON, nullable=True)
    mitigations: Mapped[list | None] = mapped_column(JSON, nullable=True)
    data_sources: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    tactic: Mapped["FraudTactic"] = relationship("FraudTactic", back_populates="techniques")
    detections: Mapped[list["FraudTechniqueDetection"]] = relationship("FraudTechniqueDetection", back_populates="technique", cascade="all, delete-orphan")


class FraudTechniqueDetection(Base):
    __tablename__ = "fraud_technique_detections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    technique_id: Mapped[str] = mapped_column(String(36), ForeignKey("fraud_techniques.id"), nullable=False)
    engine_name: Mapped[str] = mapped_column(String(100), nullable=False)
    rule_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    score: Mapped[float] = mapped_column(Float, default=1.0)

    technique: Mapped["FraudTechnique"] = relationship("FraudTechnique", back_populates="detections")
