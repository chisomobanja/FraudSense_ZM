"""
Screenshots API - upload, OCR extraction, review queue, and annotation endpoints.

POST  /screenshots/upload          Any logged-in user - upload image, run OCR
GET   /screenshots/pending         Analyst/Admin - review queue
GET   /screenshots/stats           Admin - training readiness stats
GET   /screenshots/{id}            Analyst/Admin - single record + image URL
POST  /screenshots/{id}/annotate   Analyst/Admin - confirm fields + fraud label
POST  /screenshots/{id}/reject     Analyst/Admin - mark unusable
"""
import os
import uuid
import aiofiles
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from app.database import get_db
from app.models.screenshot_sample import ScreenshotSample, ScreenshotStatus
from app.models.user import User
from app.core.auth import get_current_user, require_analyst
from app.config import settings
from app.services.ocr_extractor import extract_from_image
from app.services.auto_retrain import maybe_trigger_retrain
import structlog

router = APIRouter(prefix="/screenshots", tags=["Screenshots"])
logger = structlog.get_logger()

SCREENSHOTS_DIR = os.path.join(settings.UPLOADS_DIR, "screenshots")
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}
MAX_FILE_SIZE_MB = 20


# ── Upload & OCR ──────────────────────────────────────────────────────────────

@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_screenshot(
    file: UploadFile = File(...),
    notes: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a transaction screenshot. Immediately runs Tesseract OCR and
    returns extracted fields + confidence score.

    - confidence >= 0.70 → fields pre-filled, user can confirm in one click
    - confidence <  0.70 → screenshot queued for team manual annotation
    """
    # Validate file extension
    ext = os.path.splitext(file.filename or "")[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    # Read & size-check
    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(status_code=413, detail=f"File too large ({size_mb:.1f} MB). Max {MAX_FILE_SIZE_MB} MB.")

    # Save to disk
    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
    filename = f"{uuid.uuid4()}{ext}"
    file_path = os.path.join(SCREENSHOTS_DIR, filename)
    async with aiofiles.open(file_path, "wb") as f:
        await f.write(content)

    image_url = f"/uploads/screenshots/{filename}"

    # Run OCR extraction
    ocr_result = extract_from_image(file_path)

    # Create DB record
    sample = ScreenshotSample(
        image_filename=filename,
        image_url=image_url,
        status=ScreenshotStatus.PENDING,
        notes=notes,
        ocr_raw_text=ocr_result.get("raw_text", ""),
        ocr_confidence=ocr_result.get("confidence", 0.0),
        uploaded_by=current_user.id,
    )
    db.add(sample)
    await db.commit()
    await db.refresh(sample)

    logger.info(
        "screenshot_uploaded",
        id=sample.id,
        confidence=sample.ocr_confidence,
        uploader=current_user.email,
    )

    return {
        "id": sample.id,
        "image_url": image_url,
        "ocr_confidence": sample.ocr_confidence,
        "extracted": ocr_result.get("extracted", {}),
        "needs_review": sample.ocr_confidence < 0.70,
        "message": (
            "Fields auto-extracted - please review and confirm."
            if sample.ocr_confidence >= 0.70
            else "Low OCR confidence - screenshot added to review queue for manual annotation."
        ),
    }


# ── Review queue ──────────────────────────────────────────────────────────────

@router.get("/pending")
async def list_pending_screenshots(
    skip: int = 0,
    limit: int = 50,
    status_filter: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    """List screenshots awaiting annotation or review."""
    q = select(ScreenshotSample).order_by(desc(ScreenshotSample.created_at)).offset(skip).limit(limit)
    if status_filter:
        try:
            q = q.where(ScreenshotSample.status == ScreenshotStatus(status_filter))
        except ValueError:
            pass
    result = await db.execute(q)
    samples = result.scalars().all()

    return [
        {
            "id": s.id,
            "image_url": s.image_url,
            "status": s.status,
            "ocr_confidence": s.ocr_confidence,
            "notes": s.notes,
            "uploaded_by": s.uploaded_by,
            "created_at": s.created_at.isoformat(),
            "reviewed_at": s.reviewed_at.isoformat() if s.reviewed_at else None,
            "is_fraud": s.is_fraud,
            "amount": s.amount,
            "provider": s.provider,
        }
        for s in samples
    ]


# ── Stats ─────────────────────────────────────────────────────────────────────

@router.get("/stats")
async def screenshot_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    """Return annotation counts and training readiness information."""
    from app.services.auto_retrain import RETRAIN_EVERY_N

    total_q = await db.execute(select(func.count()).select_from(ScreenshotSample))
    total = total_q.scalar() or 0

    pending_q = await db.execute(
        select(func.count()).select_from(ScreenshotSample).where(ScreenshotSample.status == ScreenshotStatus.PENDING)
    )
    pending = pending_q.scalar() or 0

    annotated_q = await db.execute(
        select(func.count()).select_from(ScreenshotSample).where(ScreenshotSample.status == ScreenshotStatus.ANNOTATED)
    )
    annotated = annotated_q.scalar() or 0

    rejected_q = await db.execute(
        select(func.count()).select_from(ScreenshotSample).where(ScreenshotSample.status == ScreenshotStatus.REJECTED)
    )
    rejected = rejected_q.scalar() or 0

    fraud_q = await db.execute(
        select(func.count()).select_from(ScreenshotSample).where(
            ScreenshotSample.status == ScreenshotStatus.ANNOTATED,
            ScreenshotSample.is_fraud == True,
        )
    )
    fraud_count = fraud_q.scalar() or 0

    next_retrain_in = RETRAIN_EVERY_N - (annotated % RETRAIN_EVERY_N) if annotated % RETRAIN_EVERY_N != 0 else 0

    return {
        "total": total,
        "pending": pending,
        "annotated": annotated,
        "rejected": rejected,
        "fraud_count": fraud_count,
        "legit_count": annotated - fraud_count,
        "next_retrain_in": next_retrain_in,
        "retrain_every_n": RETRAIN_EVERY_N,
        "training_mode": "real_data_only",
    }


# ── Get single screenshot ─────────────────────────────────────────────────────

@router.get("/{screenshot_id}")
async def get_screenshot(
    screenshot_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    sample = await _get_or_404(db, screenshot_id)
    return {
        "id": sample.id,
        "image_url": sample.image_url,
        "status": sample.status,
        "ocr_confidence": sample.ocr_confidence,
        "ocr_raw_text": sample.ocr_raw_text,
        "notes": sample.notes,
        "uploaded_by": sample.uploaded_by,
        "reviewed_by": sample.reviewed_by,
        "created_at": sample.created_at.isoformat(),
        "reviewed_at": sample.reviewed_at.isoformat() if sample.reviewed_at else None,
        # Annotated fields
        "amount": sample.amount,
        "currency": sample.currency,
        "sender_account": sample.sender_account,
        "sender_name": sample.sender_name,
        "receiver_account": sample.receiver_account,
        "receiver_name": sample.receiver_name,
        "provider": sample.provider,
        "payment_method": sample.payment_method,
        "merchant_category": sample.merchant_category,
        "location_city": sample.location_city,
        "is_vpn": sample.is_vpn,
        "is_proxy": sample.is_proxy,
        "is_fraud": sample.is_fraud,
    }


# ── Annotate (confirm fields + fraud label) ───────────────────────────────────

@router.post("/{screenshot_id}/annotate", status_code=status.HTTP_200_OK)
async def annotate_screenshot(
    screenshot_id: str,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    """
    Save the confirmed transaction fields and fraud label.
    Triggers an automatic model retrain every RETRAIN_EVERY_N annotations.

    Required payload fields:
      amount (float), sender_account (str), receiver_account (str),
      provider (str), payment_method (str), merchant_category (str),
      is_fraud (bool)

    Optional: currency, sender_name, receiver_name, location_city, is_vpn, is_proxy
    """
    sample = await _get_or_404(db, screenshot_id)
    if sample.status == ScreenshotStatus.ANNOTATED:
        raise HTTPException(status_code=409, detail="Screenshot already annotated.")
    if sample.status == ScreenshotStatus.REJECTED:
        raise HTTPException(status_code=409, detail="Cannot annotate a rejected screenshot.")

    # Validate required fields
    for required in ("amount", "sender_account", "receiver_account", "provider", "is_fraud"):
        if required not in payload:
            raise HTTPException(status_code=422, detail=f"Missing required field: {required}")

    # Apply annotation
    sample.amount = float(payload["amount"])
    sample.currency = payload.get("currency", "ZMW")
    sample.sender_account = str(payload["sender_account"])
    sample.sender_name = payload.get("sender_name")
    sample.receiver_account = str(payload["receiver_account"])
    sample.receiver_name = payload.get("receiver_name")
    sample.provider = str(payload["provider"]).lower()
    sample.payment_method = payload.get("payment_method", "mobile_money")
    sample.merchant_category = payload.get("merchant_category", "mobile_money_transfer")
    sample.location_city = payload.get("location_city")
    sample.is_vpn = bool(payload.get("is_vpn", False))
    sample.is_proxy = bool(payload.get("is_proxy", False))
    sample.is_fraud = bool(payload["is_fraud"])
    sample.status = ScreenshotStatus.ANNOTATED
    sample.reviewed_by = current_user.id
    sample.reviewed_at = datetime.now(timezone.utc)

    await db.commit()

    # Count total annotated samples → maybe trigger auto-retrain
    count_q = await db.execute(
        select(func.count()).select_from(ScreenshotSample).where(
            ScreenshotSample.status == ScreenshotStatus.ANNOTATED
        )
    )
    annotated_count = count_q.scalar() or 0
    retrain_triggered = await maybe_trigger_retrain(annotated_count)

    logger.info(
        "screenshot_annotated",
        id=screenshot_id,
        is_fraud=sample.is_fraud,
        annotated_count=annotated_count,
        retrain_triggered=retrain_triggered,
        reviewer=current_user.email,
    )

    return {
        "id": screenshot_id,
        "status": "annotated",
        "annotated_count": annotated_count,
        "retrain_triggered": retrain_triggered,
        "message": (
            f"Annotation saved. Auto-retrain triggered ({annotated_count} total samples)."
            if retrain_triggered
            else f"Annotation saved. {annotated_count} confirmed samples. Model retrains every 10."
        ),
    }


# ── Reject ────────────────────────────────────────────────────────────────────

@router.post("/{screenshot_id}/reject", status_code=status.HTTP_200_OK)
async def reject_screenshot(
    screenshot_id: str,
    payload: dict = {},
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    """Mark a screenshot as unusable (blurry, unreadable, wrong format)."""
    sample = await _get_or_404(db, screenshot_id)
    if sample.status != ScreenshotStatus.PENDING:
        raise HTTPException(status_code=409, detail=f"Cannot reject - status is already '{sample.status}'.")

    sample.status = ScreenshotStatus.REJECTED
    sample.reviewed_by = current_user.id
    sample.reviewed_at = datetime.now(timezone.utc)
    if payload.get("reason"):
        sample.notes = (sample.notes or "") + f" | Rejected: {payload['reason']}"

    await db.commit()
    logger.info("screenshot_rejected", id=screenshot_id, reviewer=current_user.email)
    return {"id": screenshot_id, "status": "rejected"}


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_or_404(db: AsyncSession, screenshot_id: str) -> ScreenshotSample:
    result = await db.execute(select(ScreenshotSample).where(ScreenshotSample.id == screenshot_id))
    sample = result.scalar_one_or_none()
    if not sample:
        raise HTTPException(status_code=404, detail="Screenshot not found.")
    return sample
