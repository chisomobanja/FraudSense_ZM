import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import String, DateTime, Enum, JSON, Boolean, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class ReportCategory(str, PyEnum):
    MOBILE_MONEY_FRAUD = "mobile_money_fraud"
    IMPERSONATION = "impersonation"
    PHISHING = "phishing"
    INVESTMENT_SCAM = "investment_scam"
    LOAN_FRAUD = "loan_fraud"
    OTHER = "other"


class ReportStatus(str, PyEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class ApiKeyTier(str, PyEnum):
    FREE = "free"
    STARTER = "starter"
    BUSINESS = "business"
    ENTERPRISE = "enterprise"


class ScamReport(Base):
    __tablename__ = "scam_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    phone_number: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    category: Mapped[ReportCategory] = mapped_column(
        Enum(ReportCategory, values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    # Verbatim scam message text (SMS/WhatsApp/call script), separate from the
    # reporter's narrative in `description`. This is the actual training
    # signal for a future scam-message classifier -- a paraphrase isn't.
    # Optional since not every report has a message (e.g. a phone call scam).
    message_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    reporter_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    evidence_urls: Mapped[list | None] = mapped_column(JSON, nullable=True)
    evidence_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ReportStatus] = mapped_column(
        Enum(ReportStatus, values_callable=lambda x: [e.value for e in x]),
        default=ReportStatus.PENDING,
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    upvotes: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class BusinessApiKey(Base):
    __tablename__ = "business_api_keys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(12), nullable=False)
    tier: Mapped[ApiKeyTier] = mapped_column(
        Enum(ApiKeyTier, values_callable=lambda x: [e.value for e in x]),
        default=ApiKeyTier.FREE,
    )
    daily_limit: Mapped[int] = mapped_column(Integer, default=100)
    usage_today: Mapped[int] = mapped_column(Integer, default=0)
    usage_reset_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    total_lookups: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
