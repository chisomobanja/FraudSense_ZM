from datetime import datetime, timedelta, timezone

from app.ml.sequence_signals import SequenceSignalTracker


def tx(ts, sender, receiver, amount=100.0, category="mobile_money_transfer"):
    return {
        "timestamp": ts.isoformat(), "sender_account": sender,
        "receiver_account": receiver, "amount": amount,
        "merchant_category": category,
    }


def test_sender_velocity_fires_on_fifth_event():
    tracker = SequenceSignalTracker()
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    scores = [
        tracker.score(tx(start + timedelta(seconds=i * 15), "sender", f"r{i}"))[0]
        for i in range(5)
    ]
    assert scores[:4] == [0.0] * 4
    assert scores[4] == 0.9


def test_receiver_fan_in_requires_multiple_senders():
    tracker = SequenceSignalTracker()
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    scores = [
        tracker.score(tx(start + timedelta(seconds=i * 15), f"s{i}", "collector"))[0]
        for i in range(5)
    ]
    assert scores[4] == 0.85


def test_cash_out_after_inbound_transfer():
    tracker = SequenceSignalTracker()
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    tracker.score(tx(start, "victim", "mule", 5_000))
    score, reasons = tracker.score(tx(
        start + timedelta(minutes=10), "mule", "cashpoint", 4_500, "atm_withdrawal"
    ))
    assert score == 0.85
    assert "rapid inbound-to-cash-out" in reasons
