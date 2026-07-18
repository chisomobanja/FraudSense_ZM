import pytest
from app.ml.graph_analyzer import GraphAnalyzer


@pytest.fixture
def graph():
    g = GraphAnalyzer()
    g.add_transaction("alice", "bob", 100.0, "tx1")
    g.add_transaction("alice", "charlie", 200.0, "tx2")
    g.add_transaction("bob", "charlie", 50.0, "tx3")
    g.add_transaction("dave", "eve", 300.0, "tx4")
    g.is_loaded = True
    return g


def test_add_transaction_creates_nodes(graph):
    assert graph.graph.has_node("alice")
    assert graph.graph.has_node("bob")
    assert graph.graph.has_node("charlie")
    assert graph.graph.number_of_nodes() == 5


def test_add_transaction_tracks_volume(graph):
    assert graph.graph.nodes["alice"]["total_sent"] == 300.0
    assert graph.graph.nodes["bob"]["total_received"] == 100.0
    assert graph.graph.nodes["charlie"]["total_received"] == 250.0


def test_score_account_low_connectivity(graph):
    score, reasons = graph.score_account("dave")
    assert score == 0.0
    assert len(reasons) == 0


def test_score_account_high_connectivity(graph):
    score, reasons = graph.score_account("alice")
    assert score >= 0.0
    assert isinstance(reasons, list)


def test_score_unknown_account(graph):
    score, reasons = graph.score_account("unknown")
    assert score == 0.0
    assert len(reasons) == 0


def test_find_fraud_rings(graph):
    rings = graph.find_fraud_rings(min_size=2)
    assert len(rings) >= 1
    alice_ring = [r for r in rings if "alice" in r]
    assert len(alice_ring) == 1


def test_get_network_for_entity(graph):
    result = graph.get_network_for_entity("alice", depth=1)
    assert len(result["nodes"]) > 0
    assert len(result["edges"]) > 0
    center = [n for n in result["nodes"] if n["is_center"]]
    assert len(center) == 1
    assert center[0]["id"] == "alice"


def test_get_network_for_unknown_entity(graph):
    result = graph.get_network_for_entity("nobody")
    assert result == {"nodes": [], "edges": []}


def test_graph_not_loaded_returns_fail_score():
    g = GraphAnalyzer()
    assert g.is_loaded is False
    score, reasons = g.score_account("alice")
    assert score == 0.0
    assert len(reasons) == 0
    assert g.find_fraud_rings() == []
