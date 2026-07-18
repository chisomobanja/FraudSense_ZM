import os
import json
import numpy as np
import joblib
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass, field
from app.config import settings
import structlog

logger = structlog.get_logger()

KG_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "knowledge_graph.pkl")

RELATIONSHIP_TYPES = {
    "owns": "owns",
    "uses": "uses",
    "transferred_to": "transferred_to",
    "reported_in": "reported_in",
    "connected_to": "connected_to",
    "appeared_with": "appeared_with",
    "registered_by": "registered_by",
    "hosts": "hosts",
    "linked_to": "linked_to",
}

NODE_TYPES = [
    "person", "phone_number", "account", "transaction",
    "device", "website", "location", "social_media_profile",
    "email", "crypto_wallet", "ip_address",
    "organization", "merchant",
]


@dataclass
class KnowledgeNode:
    id: str
    node_type: str
    label: str
    properties: Dict[str, Any] = field(default_factory=dict)
    risk_score: float = 0.0
    report_count: int = 0


@dataclass
class KnowledgeEdge:
    source_id: str
    target_id: str
    relationship_type: str
    weight: float = 1.0
    properties: Dict[str, Any] = field(default_factory=dict)


class KnowledgeGraph:
    def __init__(self):
        self.nodes: Dict[str, KnowledgeNode] = {}
        self.edges: List[KnowledgeEdge] = []
        self.adjacency: Dict[str, Dict[str, List[KnowledgeEdge]]] = {}
        self.is_loaded = False

    def load(self) -> bool:
        if os.path.exists(KG_PATH):
            try:
                data = joblib.load(KG_PATH)
                self.nodes = data.get("nodes", {})
                self.edges = data.get("edges", [])
                self.adjacency = data.get("adjacency", {})
                self.is_loaded = True
                logger.info("knowledge_graph_loaded", nodes=len(self.nodes), edges=len(self.edges))
                return True
            except Exception as e:
                logger.error("knowledge_graph_load_failed", error=str(e))
        self.is_loaded = False
        return False

    def save(self):
        os.makedirs(os.path.dirname(KG_PATH), exist_ok=True)
        joblib.dump({
            "nodes": self.nodes,
            "edges": self.edges,
            "adjacency": self.adjacency,
        }, KG_PATH)

    def add_node(self, node_id: str, node_type: str, label: str = None,
                 properties: Dict[str, Any] = None, risk_score: float = 0.0) -> KnowledgeNode:
        if node_id not in self.nodes:
            self.nodes[node_id] = KnowledgeNode(
                id=node_id,
                node_type=node_type,
                label=label or node_id[:12],
                properties=properties or {},
                risk_score=risk_score,
            )
            self.adjacency[node_id] = {}
        else:
            existing = self.nodes[node_id]
            if properties:
                existing.properties.update(properties)
            if risk_score > existing.risk_score:
                existing.risk_score = risk_score
        return self.nodes[node_id]

    def add_edge(self, source_id: str, target_id: str, rel_type: str,
                 weight: float = 1.0, properties: Dict[str, Any] = None):
        if source_id not in self.nodes:
            self.add_node(source_id, "unknown", label=source_id[:12])
        if target_id not in self.nodes:
            self.add_node(target_id, "unknown", label=target_id[:12])

        edge = KnowledgeEdge(
            source_id=source_id,
            target_id=target_id,
            relationship_type=rel_type,
            weight=weight,
            properties=properties or {},
        )
        self.edges.append(edge)
        if target_id not in self.adjacency[source_id]:
            self.adjacency[source_id][target_id] = []
        self.adjacency[source_id][target_id].append(edge)

    def get_entity_network(self, entity_id: str, depth: int = 2,
                           max_nodes: int = 100) -> Dict[str, Any]:
        if entity_id not in self.nodes:
            return {"nodes": [], "edges": []}

        subgraph_ids = {entity_id}
        frontier = {entity_id}
        for _ in range(depth):
            new_frontier = set()
            for nid in frontier:
                for target_id in self.adjacency.get(nid, {}):
                    if target_id not in subgraph_ids:
                        new_frontier.add(target_id)
                        subgraph_ids.add(target_id)
                for source_id in self.adjacency:
                    if entity_id in self.adjacency[source_id] and source_id not in subgraph_ids:
                        new_frontier.add(source_id)
                        subgraph_ids.add(source_id)
            frontier = new_frontier
            if len(subgraph_ids) > max_nodes:
                break

        nodes_out = []
        for nid in subgraph_ids:
            node = self.nodes.get(nid)
            if node:
                nodes_out.append({
                    "id": nid,
                    "label": node.label,
                    "type": node.node_type,
                    "risk_score": node.risk_score,
                    "is_center": nid == entity_id,
                })

        edges_out = []
        for edge in self.edges:
            if edge.source_id in subgraph_ids and edge.target_id in subgraph_ids:
                edges_out.append({
                    "source": edge.source_id,
                    "target": edge.target_id,
                    "relationship": edge.relationship_type,
                    "weight": edge.weight,
                })

        return {"nodes": nodes_out, "edges": edges_out}

    def find_paths(self, source_id: str, target_id: str, max_depth: int = 4) -> List[List[str]]:
        paths = []
        visited = set()

        def dfs(current: str, path: List[str], depth: int):
            if depth > max_depth:
                return
            if current == target_id:
                paths.append(path + [current])
                return
            if current in visited:
                return
            visited.add(current)
            for neighbor in self.adjacency.get(current, {}):
                dfs(neighbor, path + [current], depth + 1)
            visited.remove(current)

        dfs(source_id, [], 0)
        return paths

    def get_connected_entities(self, entity_id: str, rel_type: str = None) -> List[KnowledgeNode]:
        connected = []
        for edge in self.edges:
            if edge.source_id == entity_id:
                connected.append((edge, self.nodes.get(edge.target_id)))
            elif edge.target_id == entity_id:
                connected.append((edge, self.nodes.get(edge.source_id)))

        results = []
        for edge, node in connected:
            if node and (rel_type is None or edge.relationship_type == rel_type):
                results.append(node)
        return results

    def find_clusters(self, min_size: int = 3) -> List[List[str]]:
        import networkx as nx
        G = nx.Graph()
        for edge in self.edges:
            G.add_edge(edge.source_id, edge.target_id, weight=edge.weight)
        components = list(nx.connected_components(G))
        return [sorted(c) for c in components if len(c) >= min_size]

    def get_statistics(self) -> Dict[str, Any]:
        type_counts: Dict[str, int] = {}
        for node in self.nodes.values():
            type_counts[node.node_type] = type_counts.get(node.node_type, 0) + 1
        rel_counts: Dict[str, int] = {}
        for edge in self.edges:
            rel_counts[edge.relationship_type] = rel_counts.get(edge.relationship_type, 0) + 1
        return {
            "total_nodes": len(self.nodes),
            "total_edges": len(self.edges),
            "node_types": type_counts,
            "relationship_types": rel_counts,
        }

knowledge_graph = KnowledgeGraph()
