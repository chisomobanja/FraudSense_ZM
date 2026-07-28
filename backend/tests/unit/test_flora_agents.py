from app.flora.agents import evaluate_transaction_signal
from app.models.flora import FloraActionType


def test_flora_agent_blocks_critical_transaction():
    decision = evaluate_transaction_signal({
        "risk_score": 0.95,
        "payload": {
            "risk_level": "critical",
            "amount": 25000,
            "sender_account": "0977123456",
            "receiver_account": "0966123456",
        },
    })

    assert decision.action_type == FloraActionType.BLOCK
    assert "critical" in decision.reason.lower()
    assert decision.confidence >= 0.95


def test_flora_agent_reviews_medium_risk_transaction():
    decision = evaluate_transaction_signal({
        "risk_score": 0.55,
        "payload": {
            "risk_level": "medium",
            "amount": 500,
            "sender_account": "0977123456",
            "receiver_account": "0966123456",
        },
    })

    assert decision.action_type == FloraActionType.REVIEW
    assert "review" in decision.reason.lower()


def test_flora_agent_allows_low_risk_transaction():
    decision = evaluate_transaction_signal({
        "risk_score": 0.1,
        "payload": {
            "risk_level": "low",
            "amount": 100,
        },
    })

    assert decision.action_type == FloraActionType.ALLOW
    assert "allow" in decision.reason.lower()
