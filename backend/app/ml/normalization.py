import re
from typing import Any

def normalize_phone(phone: Any) -> str:
    """
    Standardize Zambian phone numbers to 09x/07x format.
    Handles +260, 260, and varying whitespace/dashes.
    """
    if not phone:
        return ""
    
    # Remove all non-digits
    digits = re.sub(r"\D", "", str(phone))
    
    # Handle +260 or 260 prefix
    if digits.startswith("260"):
        digits = "0" + digits[3:]
    
    # Ensure it starts with 0 and has 10 digits
    if len(digits) == 9 and not digits.startswith("0"):
        digits = "0" + digits
        
    return digits

def normalize_amount(amount: Any) -> float:
    """Ensure amount is a float, handling potential string/decimal inputs."""
    try:
        if amount is None:
            return 0.0
        return float(str(amount).replace(",", ""))
    except (ValueError, TypeError):
        return 0.0

def normalize_category(category: Any) -> str:
    """Normalize merchant/provider categories to lowercase slugs."""
    if not category:
        return "unknown"
    return str(category).lower().strip().replace(" ", "_")

def normalize_transaction(tx: dict[str, Any]) -> dict[str, Any]:
    """Apply all normalizations to a transaction dictionary."""
    return {
        **tx,
        "amount": normalize_amount(tx.get("amount")),
        "sender_account": normalize_phone(tx.get("sender_account")),
        "receiver_account": normalize_phone(tx.get("receiver_account")),
        "provider": normalize_category(tx.get("provider")),
        "payment_method": normalize_category(tx.get("payment_method")),
        "merchant_category": normalize_category(tx.get("merchant_category")),
    }


# A bare 9-digit string is only treated as a mobile number when it starts with 7 or 9,
# so 9-digit bank/merchant IDs are not rewritten.
_ZM_MSISDN_RE = re.compile(r"^(?:(?:\+?260|0)(\d{9})|([79]\d{8}))$")


def canonical_account(account: Any) -> str:
    """Canonical key for an account identifier.

    Zambian phone numbers (+260971234567, 260971234567, 0971234567, 971234567,
    "097 123 4567") all collapse to the local 0XXXXXXXXX form. Anything else
    (foreign MSISDNs, bank/merchant IDs) is only whitespace-stripped.

    Velocity windows, graph nodes, history lookups and entity resolution are all
    keyed on this string, so without it a scammer evades every per-account
    control by alternating number formats.
    """
    if account is None:
        return ""
    text = str(account).strip()
    compact = re.sub(r"[\s\-().]", "", text)
    match = _ZM_MSISDN_RE.match(compact)
    if match:
        return "0" + (match.group(1) or match.group(2))
    return text
