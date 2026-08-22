import json
import os
import structlog
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from typing import List, Optional
from app.database import get_db
from app.models.user import User
from app.models.tenant import Tenant
from app.models.subscription import (
    SubscriptionPlan, SubscriptionTier, SubscriptionStatus,
    TenantSubscription,
)
from app.schemas.subscription import (
    SubscriptionPlanRead, TenantSubscriptionRead,
    BillingPortalResponse, CreateCheckoutSession, CheckoutSessionResponse,
    UpdateBillingInfo,
)
from app.core.auth import get_current_user, require_admin
from app.config import settings

router = APIRouter(prefix="/billing", tags=["Billing"])
logger = structlog.get_logger()

PLANS_DATA = [
    {
        "tier": "free",
        "name": "Free",
        "description": "Basic fraud intelligence for individuals and small tests",
        "price_zmw": 0,
        "daily_lookups": 100,
        "monthly_scoring": 100,
        "features": {
            "community_lookup": True,
            "basic_risk_score": True,
            "scam_reporting": True,
            "api_access": True,
        },
        "sort_order": 0,
    },
    {
        "tier": "starter",
        "name": "Starter",
        "description": "For growing fintechs and mobile money agents",
        "price_zmw": 199,
        "daily_lookups": 10_000,
        "monthly_scoring": 5_000,
        "features": {
            "community_lookup": True,
            "fraud_scoring_api": True,
            "confidence_scoring": True,
            "category_breakdown": True,
            "csv_bulk_lookup": True,
            "email_support": True,
        },
        "sort_order": 1,
    },
    {
        "tier": "business",
        "name": "Business",
        "description": "For established financial institutions and high-volume platforms",
        "price_zmw": 990,
        "daily_lookups": 100_000,
        "monthly_scoring": 100_000,
        "features": {
            "community_lookup": True,
            "fraud_scoring_api": True,
            "confidence_scoring": True,
            "category_breakdown": True,
            "csv_bulk_lookup": True,
            "webhook_alerts": True,
            "priority_support": True,
            "sla_guarantee": True,
            "case_management": True,
        },
        "sort_order": 2,
    },
    {
        "tier": "enterprise",
        "name": "Enterprise",
        "description": "Custom deployment with dedicated infrastructure and support",
        "price_zmw": 0,
        "daily_lookups": 10_000_000,
        "monthly_scoring": 10_000_000,
        "features": {
            "community_lookup": True,
            "fraud_scoring_api": True,
            "confidence_scoring": True,
            "category_breakdown": True,
            "csv_bulk_lookup": True,
            "webhook_alerts": True,
            "priority_support": True,
            "sla_guarantee": True,
            "case_management": True,
            "on_premise_deployment": True,
            "dedicated_account_manager": True,
            "custom_integrations": True,
            "whitelabel_option": True,
        },
        "sort_order": 3,
    },
]


async def _ensure_plans_seeded(db: AsyncSession):
    for plan_data in PLANS_DATA:
        existing = await db.execute(
            select(SubscriptionPlan).where(SubscriptionPlan.tier == plan_data["tier"])
        )
        if not existing.scalar_one_or_none():
            plan = SubscriptionPlan(
                tier=plan_data["tier"],
                name=plan_data["name"],
                description=plan_data["description"],
                price_zmw=plan_data["price_zmw"],
                daily_lookups=plan_data["daily_lookups"],
                monthly_scoring=plan_data["monthly_scoring"],
                features=plan_data["features"],
                sort_order=plan_data["sort_order"],
            )
            db.add(plan)
    await db.commit()


async def _get_or_create_subscription(tenant_id: str, db: AsyncSession) -> TenantSubscription:
    result = await db.execute(
        select(TenantSubscription).where(TenantSubscription.tenant_id == tenant_id)
    )
    sub = result.scalar_one_or_none()
    if not sub:
        sub = TenantSubscription(tenant_id=tenant_id)
        db.add(sub)
        await db.commit()
        await db.refresh(sub)
    return sub


@router.get("/plans", response_model=List[SubscriptionPlanRead])
async def list_plans(db: AsyncSession = Depends(get_db)):
    await _ensure_plans_seeded(db)
    result = await db.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.is_active == True).order_by(SubscriptionPlan.sort_order)
    )
    return result.scalars().all()


@router.get("/subscription", response_model=TenantSubscriptionRead)
async def get_subscription(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tenant_id = current_user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=400, detail="User not associated with a tenant")
    sub = await _get_or_create_subscription(tenant_id, db)
    return sub


@router.post("/checkout", response_model=CheckoutSessionResponse)
async def create_checkout_session(
    payload: CreateCheckoutSession,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if settings.ENVIRONMENT.lower() == "production" and not settings.is_billing_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Billing is not configured for production yet. Set Stripe secrets or hide paid checkout.",
        )

    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User not associated with a tenant")

    sub = await _get_or_create_subscription(current_user.tenant_id, db)

    sub.plan_tier = payload.tier
    sub.status = SubscriptionStatus.ACTIVE
    sub.current_period_start = datetime.now(timezone.utc)
    sub.current_period_end = datetime.now(timezone.utc) + timedelta(days=30)

    checkout_url = f"/billing/checkout/{sub.id}?tier={payload.tier.value}"
    await db.commit()

    return CheckoutSessionResponse(
        checkout_url=checkout_url,
        session_id=sub.id,
    )


@router.post("/portal", response_model=BillingPortalResponse)
async def billing_portal(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if settings.ENVIRONMENT.lower() == "production" and not settings.is_billing_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Billing portal is unavailable until Stripe is configured.",
        )

    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User not associated with a tenant")
    sub = await _get_or_create_subscription(current_user.tenant_id, db)

    return BillingPortalResponse(
        url=f"/billing/portal/{sub.id}",
        message="Payment page stub — Stripe integration coming soon. Contact sales@fraudsense.zm for Enterprise plans.",
    )


@router.patch("/billing-info")
async def update_billing_info(
    payload: UpdateBillingInfo,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User not associated with a tenant")
    sub = await _get_or_create_subscription(current_user.tenant_id, db)
    if payload.billing_email:
        sub.billing_email = payload.billing_email
    await db.commit()
    return {"message": "Billing info updated"}


@router.post("/cancel")
async def cancel_subscription(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User not associated with a tenant")
    sub = await _get_or_create_subscription(current_user.tenant_id, db)
    sub.cancel_at_period_end = True
    sub.status = SubscriptionStatus.CANCELED
    await db.commit()
    return {"message": "Subscription will be canceled at end of current period"}


@router.get("/admin/subscriptions", response_model=List[TenantSubscriptionRead])
async def admin_list_subscriptions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin()),
):
    result = await db.execute(
        select(TenantSubscription).order_by(desc(TenantSubscription.created_at))
    )
    return result.scalars().all()


@router.post("/stripe-webhook")
async def stripe_webhook_placeholder(
    db: AsyncSession = Depends(get_db),
):
    if settings.ENVIRONMENT.lower() == "production" and not settings.is_billing_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe webhook endpoint is disabled until billing is configured.",
        )

    logger.info("stripe_webhook_received", message="Stripe webhook endpoint — not yet integrated")
    return {"status": "received", "message": "Stripe integration pending. Contact sales@fraudsense.zm"}
