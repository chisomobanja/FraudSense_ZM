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
