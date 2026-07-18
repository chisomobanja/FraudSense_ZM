from typing import Dict, Any, List, Optional
from datetime import datetime
from collections import defaultdict, Counter
from app.ml.advanced_graph_analyzer import advanced_graph_analyzer
from app.ml.graph_analyzer import graph_analyzer
from app.services.osint_harvester import osint_harvester
import structlog

logger = structlog.get_logger()


LEAD_TYPES = {
    "unknown_connection": "Unknown secondary entity discovered",
    "high_value_target": "Entity with high transaction volume identified",
    "shared_infrastructure": "Multiple entities sharing same infrastructure",
    "temporal_link": "Entities active in same time window",
    "osint_discovery": "Public intelligence reveals new relationship",
    "community_overlap": "Entity appears in multiple fraud reports",
    "network_bridge": "Entity bridges two otherwise separate networks",
    "rapid_escalation": "Transaction velocity increasing rapidly",
    "cross_platform": "Same entity active across different platforms",
    "anomaly_pattern": "Unusual behavioral pattern detected",
}


class InvestigationLeadGenerator:
    def __init__(self):
        self.leads: List[Dict[str, Any]] = []

    def generate_leads(self, entity_id: str, entity_type: str,
                       metadata: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        leads = []

        network_leads = self._network_analysis_leads(entity_id, entity_type)
        leads.extend(network_leads)

        graph_leads = self._graph_analyzer_leads(entity_id)
        leads.extend(graph_leads)

        if entity_type in ("phone_number", "email", "website", "crypto_wallet"):
            osint_leads = self._osint_leads(entity_type, entity_id)
            leads.extend(osint_leads)

        for lead in leads:
            lead["generated_at"] = datetime.utcnow().isoformat()
            if "priority" not in lead:
                lead["priority"] = self._compute_priority(lead)

        self.leads.extend(leads)
        return leads

    def _network_analysis_leads(self, entity_id: str,
                                entity_type: str) -> List[Dict[str, Any]]:
        leads = []
        network = advanced_graph_analyzer.get_network_for_entity(entity_id) if hasattr(
            advanced_graph_analyzer, "get_network_for_entity"
        ) else {"nodes": [], "edges": []}

        nodes = network.get("nodes", [])
        edges = network.get("edges", [])

        if len(nodes) > 10:
            leads.append({
                "lead_type": "unknown_connection",
                "title": f"Large network: {len(nodes)} entities connected to {entity_id[:12]}",
                "description": f"Entity has {len(nodes) - 1} direct or indirect connections",
                "entities_involved": [n.get("id") for n in nodes[:10]],
                "confidence": min(len(nodes) / 50, 0.9),
                "priority": "HIGH" if len(nodes) > 20 else "MEDIUM",
            })

        if len(edges) > 5:
            unusual = self._find_unusual_connections(edges)
            for conn in unusual[:3]:
                leads.append({
                    "lead_type": "unknown_connection",
                    "title": f"Unusual link: {conn['source'][:10]} -> {conn['target'][:10]}",
                    "description": conn.get("reason", "Unexpected relationship in network"),
                    "entities_involved": [conn["source"], conn["target"]],
                    "confidence": 0.6,
                    "priority": "MEDIUM",
                })

        return leads

    def _graph_analyzer_leads(self, entity_id: str) -> List[Dict[str, Any]]:
        leads = []
        if not graph_analyzer.is_loaded:
            return leads

        score, reasons = graph_analyzer.score_account(entity_id)
        if score > 0.7:
            leads.append({
                "lead_type": "high_value_target",
                "title": f"High-risk entity (score: {score:.2f})",
                "description": "Top reasons: " + "; ".join(reasons[:3]),
                "entities_involved": [entity_id],
                "confidence": score,
                "priority": "HIGH" if score > 0.8 else "MEDIUM",
            })

        rings = graph_analyzer.find_fraud_rings(min_size=3)
        for ring in rings:
            if entity_id in ring:
                leads.append({
                    "lead_type": "network_bridge",
                    "title": f"Entity in fraud ring ({len(ring)} members)",
                    "description": f"Part of connected fraud ring with {len(ring)} members",
                    "entities_involved": list(ring),
                    "confidence": 0.75,
                    "priority": "HIGH",
                })
                break

        return leads

    def _osint_leads(self, entity_type: str, entity_value: str) -> List[Dict[str, Any]]:
        leads = []
        result = osint_harvester.enrich_report(entity_type, entity_value)
        if result.get("finding"):
            finding = result["finding"]
            related = finding.related_entities

            for rel in related:
                confidence = rel.get("confidence", 0.3)
                if confidence > 0.5:
                    leads.append({
                        "lead_type": "osint_discovery",
                        "title": f"OSINT: {rel['entity_type']} {rel['entity_value'][:20]}",
                        "description": f"Relationship: {rel.get('relationship', 'connected')}",
                        "entities_involved": [entity_value, rel["entity_value"]],
                        "confidence": confidence,
                        "priority": "HIGH" if confidence > 0.7 else "MEDIUM",
                    })
        return leads

    def _find_unusual_connections(self, edges: List[Dict]) -> List[Dict]:
        unusual = []
        for edge in edges:
            src = edge.get("source", "")
            tgt = edge.get("target", "")
            weight = edge.get("weight", 1)
            if weight > 100000:
                unusual.append({
                    "source": src, "target": tgt,
                    "reason": f"High-value connection ({weight} ZMW)",
                })
        return unusual

    def _compute_priority(self, lead: Dict[str, Any]) -> str:
        confidence = lead.get("confidence", 0)
        if confidence > 0.8:
            return "HIGH"
        elif confidence > 0.5:
            return "MEDIUM"
        return "LOW"

    def get_leads_for_entity(self, entity_id: str) -> List[Dict[str, Any]]:
        return [l for l in self.leads if entity_id in l.get("entities_involved", [])]

    def get_top_leads(self, limit: int = 20) -> List[Dict[str, Any]]:
        sorted_leads = sorted(
            self.leads,
            key=lambda l: l.get("confidence", 0) * (
                1.0 if l.get("priority") == "HIGH" else
                0.6 if l.get("priority") == "MEDIUM" else 0.3
            ),
            reverse=True,
        )
        return sorted_leads[:limit]


lead_generator = InvestigationLeadGenerator()
