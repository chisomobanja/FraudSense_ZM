import os
import json
import time
import numpy as np
import networkx as nx
import joblib
from typing import List, Dict, Any, Tuple
from app.config import settings
import structlog

logger = structlog.get_logger()

GRAPH_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "fraud_graph.pkl")

AUTO_SAVE_INTERVAL_SEC = 60
HIGH_DEGREE_THRESHOLD = 20
HIGH_BETWEENNESS_THRESHOLD = 0.3
HIGH_NEIGHBOR_ACTIVITY_THRESHOLD = 15
FLAGGED_NEIGHBOR_MIN = 3
HIGH_DEGREE_SCORE = 0.6
HIGH_BETWEENNESS_SCORE = 0.75
FLAGGED_NEIGHBOR_SCORE = 0.65
MAX_SUBGRAPH_SIZE = 100
MAX_FRAUD_RING_SIZE = 50
BETWEENNESS_SAMPLE_SIZE = 100


class GraphAnalyzer:
    """Detects fraud rings and collusion networks using graph analysis.
    Builds a transaction graph and computes centrality/community metrics."""

    def __init__(self):
        self.graph: nx.DiGraph = nx.DiGraph()
        self.is_loaded = False

    def load(self) -> bool:
        if os.path.exists(GRAPH_PATH):
            try:
                self.graph = joblib.load(GRAPH_PATH)
                self.is_loaded = True
                logger.info("graph_analyzer_loaded", nodes=self.graph.number_of_nodes())
                return True
            except Exception as e:
                logger.error("graph_analyzer_load_failed", error=str(e))
        self.is_loaded = False
        return False

    def add_transaction(self, sender: str, receiver: str, amount: float, tx_id: str):
        if not self.graph.has_node(sender):
            self.graph.add_node(sender, total_sent=0, total_received=0, tx_count=0)
        if not self.graph.has_node(receiver):
            self.graph.add_node(receiver, total_sent=0, total_received=0, tx_count=0)

        if self.graph.has_edge(sender, receiver):
            self.graph[sender][receiver]["weight"] += amount
            self.graph[sender][receiver]["count"] += 1
        else:
            self.graph.add_edge(sender, receiver, weight=amount, count=1, transactions=[tx_id])

        self.graph.nodes[sender]["total_sent"] = self.graph.nodes[sender].get("total_sent", 0) + amount
        self.graph.nodes[receiver]["total_received"] = self.graph.nodes[receiver].get("total_received", 0) + amount

        self._last_tx_time = getattr(self, "_last_tx_time", 0)
        now = time.time()
        if now - self._last_tx_time > AUTO_SAVE_INTERVAL_SEC:
            self.save()
            self._last_tx_time = now

    def score_account(self, account: str) -> Tuple[float, List[str]]:
        if not self.is_loaded or account not in self.graph:
            return settings.GRAPH_ANALYZER_FAIL_SCORE, []

        reasons = []
        score = 0.0

        try:
            undirected = self.graph.to_undirected()
            if account in undirected:
                degree = undirected.degree(account)
                if degree > HIGH_DEGREE_THRESHOLD:
                    score = max(score, HIGH_DEGREE_SCORE)
                    reasons.append(f"High connectivity: {degree} linked accounts")

                betweenness = nx.betweenness_centrality(undirected, k=min(BETWEENNESS_SAMPLE_SIZE, len(undirected)))
                if betweenness.get(account, 0) > HIGH_BETWEENNESS_THRESHOLD:
                    score = max(score, HIGH_BETWEENNESS_SCORE)
                    reasons.append("Central node in transaction network (potential money mule)")

                neighbors = list(undirected.neighbors(account))
                flagged_neighbors = sum(
                    1 for n in neighbors
                    if undirected.degree(n) > HIGH_NEIGHBOR_ACTIVITY_THRESHOLD
                )
                if flagged_neighbors >= FLAGGED_NEIGHBOR_MIN:
                    score = max(score, FLAGGED_NEIGHBOR_SCORE)
                    reasons.append(f"{flagged_neighbors} high-activity neighbors detected")
        except Exception as e:
            logger.warning("graph_scoring_failed", account=account, error=str(e))

        return score, reasons

    def find_fraud_rings(self, min_size: int = 3) -> List[List[str]]:
        if not self.is_loaded:
            return []
        try:
            undirected = self.graph.to_undirected()
            communities = list(nx.connected_components(undirected))
            return [sorted(c) for c in communities if len(c) >= min_size and len(c) <= MAX_FRAUD_RING_SIZE]
        except Exception:
            return []

    def get_network_for_entity(self, account: str, depth: int = 2) -> Dict[str, Any]:
        if account not in self.graph:
            return {"nodes": [], "edges": []}

        subgraph_nodes = {account}
        frontier = {account}
        for _ in range(depth):
            new_frontier = set()
            for node in frontier:
                new_frontier.update(self.graph.predecessors(node))
                new_frontier.update(self.graph.successors(node))
            frontier = new_frontier - subgraph_nodes
            subgraph_nodes.update(frontier)
            if len(subgraph_nodes) > MAX_SUBGRAPH_SIZE:
                break

        sub = self.graph.subgraph(subgraph_nodes)
        nodes = [
            {
                "id": n,
                "label": n[:8] + "...",
                "is_center": n == account,
                "degree": sub.degree(n),
            }
            for n in sub.nodes()
        ]
        edges = [
            {
                "source": u,
                "target": v,
                "weight": data.get("weight", 0),
                "count": data.get("count", 1),
            }
            for u, v, data in sub.edges(data=True)
        ]
        return {"nodes": nodes, "edges": edges}

    def save(self):
        os.makedirs(os.path.dirname(GRAPH_PATH), exist_ok=True)
        joblib.dump(self.graph, GRAPH_PATH)


graph_analyzer = GraphAnalyzer()
