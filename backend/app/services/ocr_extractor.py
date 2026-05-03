"""
OCR extraction service for Zambian mobile money transaction screenshots.

Pipeline:
  1. Load image with Pillow + preprocess (greyscale, sharpen, upscale)
  2. Run Tesseract OCR to get raw text
  3. Apply Zambian-provider-specific regex patterns to extract fields
  4. Compute confidence score (ratio of key fields successfully extracted)
  5. Return structured extraction result

This is the foundation of the "own model for reading screenshots".
The raw OCR text + confirmed annotations are stored so a custom
extraction model can be trained later from accumulated data.
"""

import re
import os
import io
import structlog
from typing import Any

logger = structlog.get_logger()

# ── Optional imports - graceful degradation if libs not installed ─────────────
try:
    import pytesseract
    from PIL import Image, ImageFilter, ImageOps
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False
    logger.warning("pytesseract/Pillow not installed - OCR unavailable, manual review required for all uploads")


# ── Zambian provider patterns ─────────────────────────────────────────────────

# Phone number: Zambian prefixes 09x / 07x / 096 / 097 / 076 / 077
_PHONE_RE = re.compile(r"\b(0[976]\d[\s\-]?\d{3}[\s\-]?\d{3})\b")
_PHONE_CLEAN_RE = re.compile(r"[\s\-]")

# Amount: digits with optional comma thousands separator, dot decimal, ZMW/K prefix/suffix
# Enhanced to handle common OCR misreads like '0' instead of 'O' or missing spaces
_AMOUNT_RE = re.compile(
    r"(?:ZMW|K|ZK|Kwacha|Amt|Amount)[:\s]*([\d\.,]{2,15})",
    re.IGNORECASE,
)

# Reference / transaction ID patterns
_REF_RE = re.compile(r"(?:Ref(?:erence)?|TxID|Trans(?:action)?[\s#:]+)([A-Z0-9]{6,20})", re.IGNORECASE)

# Name patterns (Firstname Lastname, ALL CAPS or Title Case, 2–4 words)
_NAME_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b")


# Provider detection keywords → (provider_slug, merchant_category, payment_method)
PROVIDER_SIGNATURES: list[tuple[list[str], str, str, str]] = [
    (["MTN MoMo", "MTN Mobile Money", "MTN Zambia", "MoMo Pay"],
     "mtn", "mobile_money_transfer", "mobile_money"),
    (["Airtel Money", "Airtel Zambia", "AirtelTigo"],
     "airtel", "mobile_money_transfer", "mobile_money"),
    (["Zamtel", "Kwacha", "Zamtel Money"],
     "zamtel", "mobile_money_transfer", "mobile_money"),
    (["ZANACO", "Zanaco", "Zambia National Commercial"],
     "zanaco", "bank_transfer", "bank_transfer"),
    (["FNB Zambia", "First National Bank"],
     "fnb", "bank_transfer", "bank_transfer"),
    (["Stanbic", "Standard Bank"],
     "stanbic", "bank_transfer", "bank_transfer"),
    (["ABSA", "Barclays"],
     "absa", "bank_transfer", "bank_transfer"),
    (["Kazang", "KAZANG"],
     "other", "airtime_purchase", "mobile_money"),
    (["Zesco", "ZESCO", "Lusaka Water"],
     "other", "utility_payment", "mobile_money"),
    (["Betway", "bet365", "Sportybet", "Hollywoodbets", "1xBet"],
     "other", "betting_gambling", "online_payment"),
]

ZAMBIAN_CITIES = {
    "lusaka", "kitwe", "ndola", "livingstone", "kabwe",
    "chipata", "mufulira", "chingola", "solwezi", "kasama",
    "mongu", "mazabuka", "kafue", "chililabombwe", "luanshya",
}


def _preprocess_image(image: "Image.Image") -> "Image.Image":
    """Convert to greyscale, upscale small images, sharpen edges for better OCR."""
    img = ImageOps.grayscale(image)
    w, h = img.size
    if w < 800:
        scale = 800 / w
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    img = img.filter(ImageFilter.SHARPEN)
    return img


def _detect_provider(text: str) -> tuple[str, str, str]:
    """Return (provider, merchant_category, payment_method) from raw OCR text."""
    for keywords, provider, merchant, method in PROVIDER_SIGNATURES:
        for kw in keywords:
            if kw.lower() in text.lower():
                return provider, merchant, method
    return "unknown", "mobile_money_transfer", "mobile_money"


def _extract_amounts(text: str) -> list[float]:
    """Extract all plausible ZMW amounts from text, sorted descending."""
    amounts = []
    for m in _AMOUNT_RE.finditer(text):
        raw = m.group(1).replace(",", "")
        # Remove trailing periods that might be end-of-sentence markers in OCR
        raw = raw.rstrip(".")
        try:
            val = float(raw)
            if 0.01 <= val <= 10_000_000:
                amounts.append(val)
        except ValueError:
            # Try one more cleanup: if there are multiple dots, it's likely a misread
            if raw.count(".") > 1:
                parts = raw.split(".")
                cleaned = "".join(parts[:-1]) + "." + parts[-1]
                try:
                    val = float(cleaned)
                    if 0.01 <= val <= 10_000_000:
                        amounts.append(val)
                except ValueError:
                    pass
    return sorted(set(amounts), reverse=True)


def _extract_phones(text: str) -> list[str]:
    """Extract Zambian phone numbers from text."""
    phones = []
    for m in _PHONE_RE.finditer(text):
        cleaned = _PHONE_CLEAN_RE.sub("", m.group(1))
        if cleaned not in phones:
            phones.append(cleaned)
    return phones


def _extract_city(text: str) -> str | None:
    words = text.lower().split()
    for word in words:
        word_clean = re.sub(r"[^a-z]", "", word)
        if word_clean in ZAMBIAN_CITIES:
            return word_clean.title()
    return None


def _compute_confidence(fields: dict[str, Any]) -> float:
    """
    Confidence = fraction of mandatory fields successfully extracted.
    Mandatory: amount, sender_account, receiver_account, provider
    """
    mandatory = ["amount", "sender_account", "receiver_account", "provider"]
    bonus = ["sender_name", "receiver_name", "location_city"]

    score = 0.0
    for f in mandatory:
        if fields.get(f) and fields[f] != "unknown":
            score += 0.20  # 4 × 20% = 80% max from mandatory
    for f in bonus:
        if fields.get(f):
            score += 0.067  # 3 × 6.7% ≈ 20% max from bonus
    return min(round(score, 3), 1.0)


def extract_from_image(image_path: str) -> dict[str, Any]:
    """
    Main entry point. Returns:
    {
        "raw_text": str,
        "confidence": float,        # 0.0–1.0
        "extracted": {
            "amount": float | None,
            "currency": "ZMW",
            "sender_account": str | None,
            "sender_name": str | None,
            "receiver_account": str | None,
            "receiver_name": str | None,
            "provider": str,
            "payment_method": str,
            "merchant_category": str,
            "location_city": str | None,
            "is_vpn": False,
            "is_proxy": False,
        }
    }
    """
    if not TESSERACT_AVAILABLE:
        return {
            "raw_text": "",
            "confidence": 0.0,
            "extracted": _empty_fields(),
            "error": "OCR engine not available - manual annotation required",
        }

    try:
        img = Image.open(image_path)
        img = _preprocess_image(img)
        raw_text: str = pytesseract.image_to_string(img, lang="eng", config="--psm 6")
    except Exception as e:
        logger.error("ocr_failed", path=image_path, error=str(e))
        return {
            "raw_text": "",
            "confidence": 0.0,
            "extracted": _empty_fields(),
            "error": str(e),
        }

    provider, merchant_category, payment_method = _detect_provider(raw_text)
    amounts = _extract_amounts(raw_text)
    phones = _extract_phones(raw_text)
    city = _extract_city(raw_text)

    # Best guesses
    amount = amounts[0] if amounts else None
    sender = phones[0] if len(phones) >= 1 else None
    receiver = phones[1] if len(phones) >= 2 else None

    # Try to extract names (Title Case sequences)
    names = _NAME_RE.findall(raw_text)
    # Filter out common non-name strings
    stopwords = {"Transaction", "Confirmed", "Mobile", "Money", "Airtel", "Zambia",
                 "MTN", "Kwacha", "Zamtel", "ZANACO", "Reference", "Balance"}
    names = [n for n in names if n.split()[0] not in stopwords]
    sender_name = names[0] if len(names) >= 1 else None
    receiver_name = names[1] if len(names) >= 2 else None

    extracted = {
        "amount": amount,
        "currency": "ZMW",
        "sender_account": sender,
        "sender_name": sender_name,
        "receiver_account": receiver,
        "receiver_name": receiver_name,
        "provider": provider,
        "payment_method": payment_method,
        "merchant_category": merchant_category,
        "location_city": city,
        "is_vpn": False,
        "is_proxy": False,
    }

    confidence = _compute_confidence(extracted)

    logger.info(
        "ocr_extraction_complete",
        confidence=confidence,
        provider=provider,
        amount=amount,
        phones_found=len(phones),
    )

    return {
        "raw_text": raw_text,
        "confidence": confidence,
        "extracted": extracted,
    }


def _empty_fields() -> dict[str, Any]:
    return {
        "amount": None,
        "currency": "ZMW",
        "sender_account": None,
        "sender_name": None,
        "receiver_account": None,
        "receiver_name": None,
        "provider": "unknown",
        "payment_method": "mobile_money",
        "merchant_category": "mobile_money_transfer",
        "location_city": None,
        "is_vpn": False,
        "is_proxy": False,
    }
