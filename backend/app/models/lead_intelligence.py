import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import String, DateTime, JSON, Float, Boolean, Text, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class InputType(str, PyEnum):
    DOMAIN = "domain"
    COMPANY = "company"
    PHONE = "phone"
    EMAIL = "email"
    PERSON = "person"
    DEEP_SEARCH = "deep_search"


class RiskLevel(str, PyEnum):
    SAFE = "safe"
    SUSPICIOUS = "suspicious"
    LIKELY_FRAUD = "likely_fraud"
    CONFIRMED_SCAM = "confirmed_scam"


class FindingStatus(str, PyEnum):
    CLEAN = "clean"
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class JobStatus(str, PyEnum):
    """Async job lifecycle for background-run investigations (deep search).

    Synchronous flows (investigate(), verify_borrower()) never set this
    explicitly and rely on the column default of COMPLETED.
    """
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class LeadInvestigation(Base):
    __tablename__ = "lead_investigations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    input_type: Mapped[InputType] = mapped_column(String(20), nullable=False, index=True)
    input_value: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    normalized_value: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Normalized identifiers used for cross-application velocity / loan-stacking
    # detection in verify_borrower(). Only populated for borrower-verification
    # investigations; unset for plain lead-intel lookups.
    subject_phone: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    subject_national_id: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    subject_email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)

    # Deep-search (name + phone + photo) job fields. Unused by the synchronous
    # investigate()/verify_borrower() flows, which stay at the default status.
    status: Mapped[str] = mapped_column(String(20), default=JobStatus.COMPLETED, server_default=JobStatus.COMPLETED, nullable=False, index=True)
    subject_name: Mapped[str | None] = mapped_column(String(500), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    spiderfoot_scan_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    photo_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    photo_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    overall_score: Mapped[float] = mapped_column(Float, default=0.0)
    risk_level: Mapped[RiskLevel] = mapped_column(String(20), default=RiskLevel.SAFE)
    verdict: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    finding_count: Mapped[int] = mapped_column(Integer, default=0)
    critical_count: Mapped[int] = mapped_column(Integer, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, default=0)
    info_count: Mapped[int] = mapped_column(Integer, default=0)
    clean_count: Mapped[int] = mapped_column(Integer, default=0)

    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    findings: Mapped[list["LeadFinding"]] = relationship("LeadFinding", back_populates="investigation", cascade="all, delete-orphan", order_by="LeadFinding.occurred_at.desc().nullslast()")


class LeadFinding(Base):
    __tablename__ = "lead_findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    investigation_id: Mapped[str] = mapped_column(String(36), ForeignKey("lead_investigations.id", ondelete="CASCADE"), nullable=False, index=True)

    check_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[FindingStatus] = mapped_column(String(20), nullable=False)

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    score_impact: Mapped[float] = mapped_column(Float, default=0.0)

    source: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    occurred_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    investigation: Mapped["LeadInvestigation"] = relationship("LeadInvestigation", back_populates="findings")
