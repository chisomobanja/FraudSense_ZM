"""In-memory chronological evaluator mirroring production sequence rules.

Used for offline holdout evaluation. It consumes only transaction fields that
are available to live scoring and never reads labels, scenarios, or techniques.
"""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime


def _timestamp(value) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()


class SequenceSignalTracker:
    def __init__(self):
        self.sender_events = defaultdict(deque)
        self.receiver_events = defaultdict(deque)

    @staticmethod
    def _trim(events, cutoff):
        while events and events[0][0] < cutoff:
            events.popleft()

    def score(self, transaction: dict) -> tuple[float, list[str]]:
        ts = _timestamp(transaction.get("timestamp"))
        sender = str(transaction.get("sender_account", "") or "")
        receiver = str(transaction.get("receiver_account", "") or "")
        amount = float(transaction.get("amount", 0) or 0)
        category = str(transaction.get("merchant_category", "") or "")
        reasons = []
        score = 0.0

        sender_history = self.sender_events[sender]
        self._trim(sender_history, ts - 86_400)
        sender_history.append((ts, receiver, amount))
        count_2m = sum(event_ts >= ts - 120 for event_ts, _, _ in sender_history)
        count_10m = sum(event_ts >= ts - 600 for event_ts, _, _ in sender_history)
        large_1h = sum(event_ts >= ts - 3600 and event_amount >= 5_000 for event_ts, _, event_amount in sender_history)
        if count_2m >= 5:
            score = max(score, 0.90); reasons.append("5+ sender transactions in 2 minutes")
        elif count_10m >= 10:
            score = max(score, 0.70); reasons.append("10+ sender transactions in 10 minutes")
        if large_1h >= 3:
            score = max(score, 0.80); reasons.append("3+ large sender transactions in 1 hour")

        receiver_history = self.receiver_events[receiver]
        self._trim(receiver_history, ts - 3600)
        receiver_history.append((ts, sender, amount))
        recent_fan_in = [event for event in receiver_history if event[0] >= ts - 120]
        unique_senders = {event[1] for event in recent_fan_in}
        if len(recent_fan_in) >= 5 and len(unique_senders) >= 4:
            score = max(score, 0.85); reasons.append("rapid receiver fan-in")

        if category == "atm_withdrawal":
            recent_inbound = [event for event in self.receiver_events[sender] if event[0] >= ts - 3600]
            if recent_inbound:
                score = max(score, 0.85); reasons.append("rapid inbound-to-cash-out")
        return score, reasons
