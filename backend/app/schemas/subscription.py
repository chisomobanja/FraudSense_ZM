from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.models.subscription import SubscriptionTier, SubscriptionStatus


class SubscriptionPlanRead(BaseModel):
    id: str
    tier: SubscriptionTier
    name: str
    description: Optional[str] = None
    price_zmw: int
    daily_lookups: int
    monthly_scoring: int
    features: Optional[dict] = None
    sort_order: int

    model_config = {"from_attributes": True}


class TenantSubscriptionRead(BaseModel):
    id: str
    tenant_id: str
    plan_tier: SubscriptionTier
    status: SubscriptionStatus
    stripe_customer_id: Optional[str] = None
    current_period_end: Optional[datetime] = None
    scoring_used_this_month: int
    lookups_used_today: int
    billing_email: Optional[str] = None
    payment_method_last4: Optional[str] = None
    cancel_at_period_end: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class BillingPortalResponse(BaseModel):
    url: str
    message: str


class CreateCheckoutSession(BaseModel):
    tier: SubscriptionTier
    success_url: Optional[str] = None
    cancel_url: Optional[str] = None


class CheckoutSessionResponse(BaseModel):
    checkout_url: str
    session_id: str


class UpdateBillingInfo(BaseModel):
    billing_email: Optional[str] = None
