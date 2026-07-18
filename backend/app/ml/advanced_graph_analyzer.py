import os
import numpy as np
import joblib
import networkx as nx
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict
from app.config import settings
import structlog

logger = structlog.get_logger()

GRAPH_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "advanced_graph.pkl")
EMBEDDING_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "node_embeddings.npy")


class AdvancedGraphAnalyzer:
    def __init__(self):
        self.graph: nx.Graph = nx.Graph()
        self.is_loaded = False
        self.communities: Dict[str, int] = {}
        self.node_embeddings: Dict[str, np.ndarray] = {}

    def load(self) -> bool:
        if os.path.exists(GRAPH_PATH):
            try:
                data = joblib.load(GRAPH_PATH)
                self.graph = data.get("graph", nx.Graph())
                self.communities = data.get("communities", {})
                self.is_loaded = True
                logger.info("advanced_graph_analyzer_loaded",
                            nodes=self.graph.number_of_nodes(),
                            communities=len(set(self.communities.values())))
                return True
            except Exception as e:
                logger.error("advanced_graph_analyzer_load_failed", error=str(e))
        self.is_loaded = False
        return False

    def save(self):
        os.makedirs(os.path.dirname(GRAPH_PATH), exist_ok=True)
        joblib.dump({
            "graph": self.graph,
            "communities": self.communities,
        }, GRAPH_PATH)
        if self.node_embeddings:
            np.save(EMBEDDING_PATH, {k: v for k, v in self.node_embeddings.items()})

    def add_relationship(self, source: str, target: str, weight: float = 1.0,
                         relationship_type: str = "connected"):
        if not self.graph.has_node(source):
            self.graph.add_node(source, node_type="unknown")
        if not self.graph.has_node(target):
            self.graph.add_node(target, node_type="unknown")
        if self.graph.has_edge(source, target):
            self.graph[source][target]["weight"] += weight
            self.graph[source][target]["count"] = self.graph[source][target].get("count", 0) + 1
        else:
            self.graph.add_edge(source, target, weight=weight, count=1, type=relationship_type)

    def run_louvain_community_detection(self) -> Dict[str, int]:
        if self.graph.number_of_nodes() < 2:
            return {}

        try:
            from community import community_louvain
            partition = community_louvain.best_partition(self.graph.to_undirected())
            self.communities = partition
            logger.info("louvain_completed", communities=len(set(partition.values())))
            return partition
        except ImportError:
            logger.warning("python-louvain not installed, using greedy modularity")
            from networkx.algorithms.community import greedy_modularity_communities
            communities = list(greedy_modularity_communities(self.graph.to_undirected()))
            partition = {}
            for i, comm in enumerate(communities):
                for node in comm:
                    partition[node] = i
            self.communities = partition
            logger.info("greedy_modularity_completed", communities=len(communities))
            return partition

    def run_leiden_community_detection(self) -> Dict[str, int]:
        if self.graph.number_of_nodes() < 2:
            return {}
        try:
            import leidenalg as la
            import igraph as ig
            g = ig.Graph.from_networkx(self.graph.to_undirected())
            partition = la.find_partition(g, la.ModularityVertexPartition)
            self.communities = {node: partition.membership[i] for i, node in enumerate(g.vs["_nx_name"])}
            logger.info("leiden_completed", communities=len(set(partition.membership)))
            return self.communities
        except ImportError:
            logger.warning("leidenalg not installed, falling back to Louvain")
            return self.run_louvain_community_detection()

    def run_node2vec(self, dimensions: int = 64, walk_length: int = 20,
                     num_walks: int = 10, p: float = 1.0, q: float = 1.0) -> Dict[str, np.ndarray]:
        if self.graph.number_of_nodes() < 2:
            return {}

        try:
            from node2vec import Node2Vec
            n2v = Node2Vec(
                self.graph.to_undirected(),
                dimensions=dimensions,
                walk_length=walk_length,
                num_walks=num_walks,
                p=p, q=q,
                workers=1,
                quiet=True,
            )
            model = n2v.fit(window=10, min_count=1, batch_words=4)
            for node in self.graph.nodes():
                try:
                    self.node_embeddings[node] = model.wv[node]
                except KeyError:
                    self.node_embeddings[node] = np.zeros(dimensions)
            logger.info("node2vec_completed", nodes=len(self.node_embeddings), dims=dimensions)
            return self.node_embeddings
        except ImportError:
            logger.warning("node2vec not installed, skipping embeddings")
            return {}

    def score_account_advanced(self, account: str) -> Tuple[float, List[str]]:
        if not self.is_loaded or account not in self.graph:
            return settings.GRAPH_ANALYZER_FAIL_SCORE, []

        reasons = []
        score = 0.0

        try:
            undirected = self.graph.to_undirected()

            degree = undirected.degree(account)
            if degree > 30:
                score = max(score, 0.65)
                reasons.append(f"Extreme connectivity: {degree} linked entities")
            elif degree > 10:
                score = max(score, 0.45)
                reasons.append(f"High connectivity: {degree} linked entities")

            if self.communities:
                comm_id = self.communities.get(account)
                if comm_id is not None:
                    comm_size = sum(1 for v in self.communities.values() if v == comm_id)
                    comm_fraud_score = self._compute_community_fraud_score(comm_id)
                    if comm_fraud_score > 0.6 and comm_size >= 3:
                        score = max(score, 0.7)
                        reasons.append(
                            f"Member of suspicious community (ID: {comm_id}, size: {comm_size}, "
                            f"fraud score: {comm_fraud_score:.2f})"
                        )

            try:
                betweenness = nx.betweenness_centrality(undirected, k=min(100, len(undirected)))
                if betweenness.get(account, 0) > 0.25:
                    score = max(score, 0.75)
                    reasons.append("High betweenness centrality - structural broker in network")
            except Exception:
                pass

            try:
                clustering = nx.clustering(undirected, account)
                if clustering < 0.1 and degree > 5:
                    score = max(score, 0.55)
                    reasons.append(f"Low clustering ({clustering:.2f}) with high degree - potential mule")
            except Exception:
                pass

            if degree > 0:
                sent = self.graph.nodes[account].get("total_sent", 0)
                received = self.graph.nodes[account].get("total_received", 0)
                if sent > 0 and received == 0:
                    score = max(score, 0.5)
                    reasons.append("Sends money only, never receives - payout account pattern")
                if received > 5 * max(sent, 1):
                    score = max(score, 0.5)
                    reasons.append("Receives significantly more than sends - collection account pattern")

        except Exception as e:
            logger.warning("advanced_graph_scoring_failed", account=account, error=str(e))

        return score, reasons

    def _compute_community_fraud_score(self, comm_id: int) -> float:
        members = [n for n, c in self.communities.items() if c == comm_id and n in self.graph]
        if not members:
            return 0.0
        scores = []
        for m in members:
            sent = self.graph.nodes[m].get("total_sent", 0)
            received = self.graph.nodes[m].get("total_received", 0)
            degree = self.graph.degree(m)
            suspicious = 0
            if sent > 0 and received == 0:
                suspicious += 1
            if degree > 10:
                suspicious += 1
            if received > 5 * max(sent, 1):
                suspicious += 1
            scores.append(suspicious / 3.0)
        return float(np.mean(scores)) if scores else 0.0

    def find_fraud_rings_advanced(self, min_size: int = 3) -> List[Dict[str, Any]]:
        if not self.is_loaded:
            return []
        rings = []
        if not self.communities:
            self.run_louvain_community_detection()

        comm_groups = defaultdict(list)
        for node, comm_id in self.communities.items():
            comm_groups[comm_id].append(node)

        for comm_id, members in comm_groups.items():
            if len(members) < min_size:
                continue
            fraud_score = self._compute_community_fraud_score(comm_id)
            if fraud_score > 0.3:
                rings.append({
                    "community_id": int(comm_id),
                    "size": len(members),
                    "fraud_score": round(fraud_score, 4),
                    "members": sorted(members)[:20],
                    "confidence": round(min(fraud_score + 0.2, 1.0), 4),
                })

        rings.sort(key=lambda r: r["fraud_score"], reverse=True)
        return rings

    def find_similar_entities(self, entity_id: str, top_k: int = 10) -> List[Dict[str, Any]]:
        if entity_id not in self.node_embeddings:
            return []
        query_emb = self.node_embeddings[entity_id]
        similarities = []
        for nid, emb in self.node_embeddings.items():
            if nid == entity_id:
                continue
            if query_emb.shape != emb.shape:
                continue
            sim = float(np.dot(query_emb, emb) / (np.linalg.norm(query_emb) * np.linalg.norm(emb) + 1e-8))
            similarities.append({"entity_id": nid, "similarity": round(sim, 4)})
        similarities.sort(key=lambda x: x["similarity"], reverse=True)
        return similarities[:top_k]

    def detect_scam_campaigns(self) -> List[Dict[str, Any]]:
        if not self.is_loaded or not self.communities:
            return []

        campaigns = []
        comm_groups = defaultdict(list)
        for node, comm_id in self.communities.items():
            comm_groups[comm_id].append(node)

        for comm_id, members in comm_groups.items():
            if len(members) < 3:
                continue

            types_in_community = defaultdict(int)
            for m in members:
                t = self.graph.nodes[m].get("node_type", "unknown")
                types_in_community[t] += 1

            has_phones = types_in_community.get("phone_number", 0) > 0
            has_accounts = types_in_community.get("account", 0) > 0
            has_websites = types_in_community.get("website", 0) > 0

            campaign_type = "unknown"
            if has_websites and has_accounts:
                campaign_type = "online_fraud_network"
            elif has_phones and has_accounts and len(members) > 5:
                campaign_type = "mobile_money_ring"
            elif has_accounts and len(members) > 10:
                campaign_type = "large_mule_network"

            fraud_score = self._compute_community_fraud_score(comm_id)
            if fraud_score > 0.3:
                campaigns.append({
                    "campaign_id": f"CAM-{comm_id}",
                    "type": campaign_type,
                    "size": len(members),
                    "fraud_score": round(fraud_score, 4),
                    "entity_types": dict(types_in_community),
                    "sample_entities": members[:10],
                    "confidence": round(min(fraud_score + 0.3, 1.0), 4),
                })

        campaigns.sort(key=lambda c: c["fraud_score"], reverse=True)
        return campaigns


advanced_graph_analyzer = AdvancedGraphAnalyzer()
