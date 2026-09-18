from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.models.community import ReportCategory, ReportStatus, ApiKeyTier


class ScamReportCreate(BaseModel):
    phone_number: str
    category: ReportCategory
    description: str
    message_text: Optional[str] = None
    reporter_email: Optional[str] = None
    evidence_description: Optional[str] = None


class ScamReportRead(BaseModel):
    id: str
    phone_number: str
    category: ReportCategory
    description: str
    message_text: Optional[str] = None
    evidence_urls: Optional[List[str]] = None
    evidence_description: Optional[str] = None
    status: ReportStatus
    review_notes: Optional[str] = None
    upvotes: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ScamReportModerationRead(ScamReportRead):
    reporter_email: Optional[str] = None
    reviewed_by_user_id: Optional[str] = None
    reviewed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class PhoneLookupResult(BaseModel):
    phone_number: str
    report_count: int
    verified_count: int
    confidence_score: float
    risk_level: str
    categories: List[str]
    reports: List[ScamReportRead]


class ApiKeyCreate(BaseModel):
    name: str
    email: str
    tier: ApiKeyTier = ApiKeyTier.FREE


class ApiKeyRead(BaseModel):
    id: str
    name: str
    email: str
    key_prefix: str
    tier: ApiKeyTier
    daily_limit: int
    usage_today: int
    total_lookups: int
    is_active: bool
    created_at: datetime
    last_used_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ApiKeyCreateResponse(ApiKeyRead):
    raw_key: str


class ScamReportReviewUpdate(BaseModel):
    status: ReportStatus
    review_notes: Optional[str] = None


class ApiKeyUpdate(BaseModel):
    is_active: Optional[bool] = None
    tier: Optional[ApiKeyTier] = None
    daily_limit: Optional[int] = None
