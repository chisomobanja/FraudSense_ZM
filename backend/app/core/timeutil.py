from datetime import datetime, timezone


def naive_utc(value: datetime | None = None) -> datetime:
    """Return `value` (default: now) as a naive UTC datetime.

    Transaction.created_at is a naive DateTime column. Comparing it, in SQL or in
    Python, against a timezone-aware datetime raises on Postgres/asyncpg and
    TypeErrors on subtraction, so every history lookup must use naive UTC.
    """
    if value is None:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value
