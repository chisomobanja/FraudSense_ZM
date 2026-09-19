import os
import uuid
import csv
import io
import json
import random
import structlog
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, BackgroundTasks, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from app.database import get_db
from app.models.user import User
from app.models.training import TrainingBatch, TrainingBatchStatus, TrainingSample
from app.schemas.training import (
    TrainingBatchRead, TrainingBatchDetail,
    UploadTrainingDataResponse, ConfirmTrainingData, ConfirmTrainingResponse,
    TrainingOverview,
)
from app.core.auth import get_current_user, require_analyst
from app.config import settings

router = APIRouter(prefix="/training", tags=["Training"])
logger = structlog.get_logger()

REPO_ROOT = Path(__file__).resolve().parents[4]
TRAINING_SCRIPT_PATH = REPO_ROOT / "backend" / "scripts" / "train_models.py"
TRAINING_DIR = os.path.join(settings.UPLOADS_DIR, "training")
ALLOWED_EXTENSIONS = {".csv", ".tsv"}
MAX_FILE_SIZE_MB = 50

ZAMBIAN_PROVIDERS = ["Airtel Money", "MTN Mobile Money", "Zamtel Kwacha", "Zanaco", "Standard Chartered", "ABS Bank"]
ZAMBIAN_MERCHANTS = {
    "mobile_money_transfer": 0.40,
    "airtime_topup": 0.15,
    "bill_payment": 0.12,
    "retail_payment": 0.10,
    "betting": 0.05,
    "loan_repayment": 0.08,
    "salary_payment": 0.05,
    "government_payment": 0.05,
}
SENDER_PREFIXES = ["+26097", "+26096", "+26095", "+26077", "+26076", "+26075"]
RECEIVER_PREFIXES = ["+26097", "+26096", "+26095", "+26077", "+26076", "+26075"]
PROXY_PROVIDERS = ["Airtel Money", "MTN Mobile Money"]


def _generate_sample_row() -> dict:
    sender_prefix = random.choice(SENDER_PREFIXES)
    receiver_prefix = random.choice(RECEIVER_PREFIXES)
    is_fraud = random.random() < 0.08
    if is_fraud:
        amount = round(random.uniform(50, 15000), 2)
        provider = random.choice(PROXY_PROVIDERS)
        is_vpn = random.random() < 0.35
        is_proxy = random.random() < 0.30
        merchant = random.choices(
            list(ZAMBIAN_MERCHANTS.keys()),
            weights=list(ZAMBIAN_MERCHANTS.values()),
        )[0]
    else:
        amount = round(random.uniform(1, 5000), 2)
        provider = random.choice(ZAMBIAN_PROVIDERS)
        is_vpn = random.random() < 0.02
        is_proxy = random.random() < 0.02
        merchant = random.choices(
            list(ZAMBIAN_MERCHANTS.keys()),
            weights=list(ZAMBIAN_MERCHANTS.values()),
        )[0]
    return {
        "amount": amount,
        "currency": "ZMW",
        "sender_account": f"{sender_prefix}{random.randint(100000, 999999)}",
        "receiver_account": f"{receiver_prefix}{random.randint(100000, 999999)}",
        "provider": provider,
        "payment_method": "mobile_money",
        "merchant_category": merchant,
        "is_vpn": str(is_vpn).lower(),
        "is_proxy": str(is_proxy).lower(),
        "is_fraud": str(is_fraud).lower(),
    }


@router.get("/sample")
async def download_sample_csv():
    rows = [_generate_sample_row() for _ in range(200)]

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=fraudsense_training_sample.csv"},
    )


EXPECTED_COLUMNS = {
    "amount": float,
    "sender_account": str,
    "receiver_account": str,
    "is_fraud": bool,
}

OPTIONAL_COLUMNS = {
    "currency": str,
    "provider": str,
    "payment_method": str,
    "merchant_category": str,
    "is_vpn": bool,
    "is_proxy": bool,
}

ALIASES = {
    "fraud": "is_fraud",
    "label": "is_fraud",
    "target": "is_fraud",
    "class": "is_fraud",
    "isfraud": "is_fraud",
    "sender": "sender_account",
    "nameorig": "sender_account",
    "name_orig": "sender_account",
    "receiver": "receiver_account",
    "recipient": "receiver_account",
    "namedest": "receiver_account",
    "name_dest": "receiver_account",
    "from": "sender_account",
    "to": "receiver_account",
    "type": "merchant_category",
    "transaction_type": "merchant_category",
}


def _normalize_headers(headers: list[str]) -> dict[str, str]:
    mapping = {}
    for h in headers:
        key = h.strip().lower().replace(" ", "_").replace("-", "_")
        if key in ALIASES:
            mapping[h] = ALIASES[key]
        elif key in EXPECTED_COLUMNS or key in OPTIONAL_COLUMNS:
            mapping[h] = key
        else:
            mapping[h] = key
    return mapping


def _parse_value(value: str, col_type: type) -> any:
    if value is None or value.strip() == "":
        return None
    value = value.strip()
    if col_type == bool:
        return value.lower() in ("1", "true", "yes", "fraud", "fraudulent")
    if col_type == float:
        try:
            return float(value.replace(",", ""))
        except ValueError:
            return None
    return value


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_training_data(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    ext = os.path.splitext(file.filename or "")[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(status_code=413, detail=f"File too large ({size_mb:.1f} MB). Max {MAX_FILE_SIZE_MB} MB.")

    os.makedirs(TRAINING_DIR, exist_ok=True)
    filename = f"{uuid.uuid4()}{ext}"
    filepath = os.path.join(TRAINING_DIR, filename)

    text = content.decode("utf-8-sig")
    with open(filepath, "w") as f:
        f.write(text)

    reader = csv.DictReader(io.StringIO(text))
    if ext == ".tsv":
        reader = csv.DictReader(io.StringIO(text), delimiter="\t")

    raw_rows = list(reader)
    if not raw_rows:
        os.remove(filepath)
        raise HTTPException(status_code=400, detail="CSV file is empty")

    header_mapping = _normalize_headers(reader.fieldnames or [])
    unknown = [h for h, mapped in header_mapping.items() if mapped not in EXPECTED_COLUMNS and mapped not in OPTIONAL_COLUMNS and mapped != h]

    preview_rows = raw_rows[:5]
    preview = []
    for row in preview_rows:
        mapped = {}
        for orig_h, val in row.items():
            mapped_h = header_mapping.get(orig_h, orig_h)
            mapped[mapped_h] = val
        preview.append(mapped)

    batch = TrainingBatch(
        tenant_id=current_user.tenant_id,
        filename=filename,
        original_filename=file.filename or "upload.csv",
        file_size_bytes=len(content),
        row_count=len(raw_rows),
        status=TrainingBatchStatus.PENDING,
        preview_data=preview,
        column_mapping=header_mapping,
        uploaded_by=current_user.id,
    )
    db.add(batch)
    await db.commit()
    await db.refresh(batch)

    has_amount = any(v == "amount" for v in header_mapping.values())
    has_sender = any(v == "sender_account" for v in header_mapping.values())
    has_receiver = any(v == "receiver_account" for v in header_mapping.values())
    has_fraud = any(v == "is_fraud" for v in header_mapping.values())

    has_required = all([has_amount, has_sender, has_receiver, has_fraud])

    return UploadTrainingDataResponse(
        batch_id=batch.id,
        filename=batch.original_filename,
        row_count=batch.row_count,
        status=batch.status,
        preview=preview,
        message=(
            "File uploaded. Map columns and confirm to feed into model training."
            if has_required
            else f"Missing required columns: expected 'amount', 'sender_account', 'receiver_account', 'is_fraud'. Unknown columns: {unknown[:3]}"
        ),
    )


@router.post("/{batch_id}/confirm")
async def confirm_training_data(
    batch_id: str,
    payload: ConfirmTrainingData,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_analyst()),
):
    result = await db.execute(select(TrainingBatch).where(TrainingBatch.id == batch_id))
    batch = result.scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=404, detail="Training batch not found")

    if batch.status != TrainingBatchStatus.PENDING:
        raise HTTPException(status_code=409, detail=f"Batch already in state: {batch.status}")

    batch.status = TrainingBatchStatus.VALIDATING
    batch.column_mapping = payload.column_mapping
    await db.commit()

    filepath = os.path.join(TRAINING_DIR, batch.filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Uploaded file not found on disk")

    with open(filepath, "r") as f:
        reader = csv.DictReader(f)
        if filepath.endswith(".tsv"):
            f.seek(0)
            reader = csv.DictReader(f, delimiter="\t")
        raw_rows = list(reader)

    reverse_map = {v: k for k, v in payload.column_mapping.items()}

    valid_count = 0
    error_count = 0
    fraud_count = 0
    errors = []

    for i, row in enumerate(raw_rows, start=2):
        try:
            amount_raw = row.get(reverse_map.get("amount", "amount"), "")
            sender_raw = row.get(reverse_map.get("sender_account", "sender_account"), "")
            receiver_raw = row.get(reverse_map.get("receiver_account", "receiver_account"), "")
            fraud_raw = row.get(reverse_map.get("is_fraud", "is_fraud"), "")

            amount = float(amount_raw.replace(",", ""))
            sender = str(sender_raw).strip()
            receiver = str(receiver_raw).strip()
            is_fraud = fraud_raw.lower() in ("1", "true", "yes", "fraud", "fraudulent")

            if not sender or not receiver:
                error_count += 1
                errors.append(f"Row {i}: empty sender or receiver")
                continue
            if amount <= 0:
                error_count += 1
                errors.append(f"Row {i}: amount must be positive")
                continue

            currency = row.get(reverse_map.get("currency", "currency"), "ZMW")
            provider = row.get(reverse_map.get("provider", "provider"), "unknown")
            payment_method = row.get(reverse_map.get("payment_method", "payment_method"), "mobile_money")
            merchant_category = row.get(reverse_map.get("merchant_category", "merchant_category"), "mobile_money_transfer")
            is_vpn = row.get(reverse_map.get("is_vpn", "is_vpn"), "false").lower() in ("1", "true", "yes")
            is_proxy = row.get(reverse_map.get("is_proxy", "is_proxy"), "false").lower() in ("1", "true", "yes")

            sample = TrainingSample(
                batch_id=batch.id,
                amount=amount,
                currency=currency,
                sender_account=sender,
                receiver_account=receiver,
                provider=provider.lower(),
                payment_method=payment_method,
                merchant_category=merchant_category,
                is_vpn=is_vpn,
                is_proxy=is_proxy,
                is_fraud=is_fraud,
            )
            db.add(sample)
            valid_count += 1
            if is_fraud:
                fraud_count += 1
        except (ValueError, TypeError, KeyError) as e:
            error_count += 1
            errors.append(f"Row {i}: {str(e)}")

    batch.valid_rows = valid_count
    batch.error_rows = error_count
    batch.fraud_count = fraud_count
    batch.legit_count = valid_count - fraud_count
    batch.errors = errors[:50]

    if error_count > valid_count:
        batch.status = TrainingBatchStatus.INVALID
        await db.commit()
        return ConfirmTrainingResponse(
            batch_id=batch.id,
            status="invalid",
            valid_rows=valid_count,
            error_rows=error_count,
            retrain_triggered=False,
            message=f"Too many errors ({error_count} errors, {valid_count} valid). Check your column mapping and data format.",
        )

    batch.status = TrainingBatchStatus.VALID
    await db.commit()

    retrain_triggered = False
    if payload.trigger_retrain and valid_count > 0:
        background_tasks.add_task(_run_training_from_batch, batch.id)
        batch.status = TrainingBatchStatus.TRAINING
        await db.commit()
        retrain_triggered = True

    return ConfirmTrainingResponse(
        batch_id=batch.id,
        status=batch.status,
        valid_rows=valid_count,
        error_rows=error_count,
        retrain_triggered=retrain_triggered,
        message=f"Validated {valid_count} rows ({fraud_count} fraud, {valid_count - fraud_count} legit). "
                f"{'Retraining started.' if retrain_triggered else 'Ready. Trigger retrain from ML Models page.'}",
    )


async def _run_training_from_batch(batch_id: str):
    import subprocess, sys
    logger.info("training_from_batch_started", batch_id=batch_id)
    try:
        result = subprocess.run(
            [sys.executable, str(TRAINING_SCRIPT_PATH), "--force"],
            capture_output=True, text=True, timeout=600,
        )
        if result.returncode != 0:
            logger.error("training_from_batch_failed", stderr=result.stderr[-2000:])
        else:
            from app.ml.model_manager import model_manager
            model_manager.load_all()
            from sqlalchemy.ext.asyncio import AsyncSession
            from app.database import AsyncSessionLocal
            async with AsyncSessionLocal() as db:
                batch = await db.get(TrainingBatch, batch_id)
                if batch:
                    batch.status = TrainingBatchStatus.COMPLETED
                    metrics_path = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "metrics.json")
                    if os.path.exists(metrics_path):
                        with open(metrics_path) as f:
                            metrics = json.load(f)
                        batch.model_version = metrics.get("version_tag", "unknown")
                    await db.commit()
    except Exception as e:
        logger.error("training_from_batch_crashed", error=str(e))
        from app.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            batch = await db.get(TrainingBatch, batch_id)
            if batch:
                batch.status = TrainingBatchStatus.FAILED
                await db.commit()


@router.get("/overview", response_model=TrainingOverview)
async def training_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    total_batches = (await db.execute(select(func.count(TrainingBatch.id)))).scalar() or 0
    total_samples = (await db.execute(select(func.count(TrainingSample.id)))).scalar() or 0
    total_fraud = (await db.execute(
        select(func.count(TrainingSample.id)).where(TrainingSample.is_fraud == True)
    )).scalar() or 0
    total_legit = total_samples - total_fraud

    recent_result = await db.execute(
        select(TrainingBatch).order_by(desc(TrainingBatch.created_at)).limit(10)
    )
    recent = recent_result.scalars().all()

    return TrainingOverview(
        total_batches=total_batches,
        total_samples=total_samples,
        total_fraud=total_fraud,
        total_legit=total_legit,
        recent_batches=[TrainingBatchRead.model_validate(b) for b in recent],
    )


@router.get("/batches", response_model=List[TrainingBatchRead])
async def list_batches(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(TrainingBatch).order_by(desc(TrainingBatch.created_at)).offset(skip).limit(limit)
    )
    return result.scalars().all()


@router.get("/batches/{batch_id}", response_model=TrainingBatchDetail)
async def get_batch(
    batch_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(TrainingBatch).where(TrainingBatch.id == batch_id))
    batch = result.scalar_one_or_none()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    return batch
