import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import String, DateTime, Float, Enum, ForeignKey, Boolean, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class ScreenshotStatus(str, PyEnum):
    PENDING = "pending"       # uploaded, awaiting review/confirmation
    ANNOTATED = "annotated"   # confirmed fields + fraud label saved → training-ready
    REJECTED = "rejected"     # blurry, unreadable, or wrong format


class ScreenshotSample(Base):
    __tablename__ = "screenshot_samples"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Image storage
    image_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    image_url: Mapped[str] = mapped_column(String(1000), nullable=False)

    # Status & workflow
    status: Mapped[ScreenshotStatus] = mapped_column(
        Enum(ScreenshotStatus, values_callable=lambda x: [e.value for e in x]),
        default=ScreenshotStatus.PENDING,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # OCR extraction results (stored for debugging + future custom model training)
    ocr_raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0.0–1.0

    # Users
    uploaded_by: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)

    # ── Annotated transaction fields (all nullable until confirmed) ─────────────
    amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="ZMW")
    sender_account: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    receiver_account: Mapped[str | None] = mapped_column(String(100), nullable=True)
    receiver_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(50), nullable=True)
    payment_method: Mapped[str] = mapped_column(String(50), default="mobile_money")
    merchant_category: Mapped[str] = mapped_column(String(100), default="mobile_money_transfer")
    location_city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_vpn: Mapped[bool] = mapped_column(Boolean, default=False)
    is_proxy: Mapped[bool] = mapped_column(Boolean, default=False)

    # Ground-truth fraud label - set during annotation
    is_fraud: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
