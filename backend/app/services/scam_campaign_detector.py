import os
import json
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict, Counter
from app.ml.knowledge_graph import knowledge_graph
from app.ml.advanced_graph_analyzer import advanced_graph_analyzer
from app.config import settings
import structlog

logger = structlog.get_logger()

CAMPAIGN_STORAGE = os.path.join(
    os.environ.get("ML_MODELS_PATH", "/app/ml_models"),
    "campaign_detections.json",
)


CAMPAIGN_PATTERNS = {
    "rapid_money_movement": {
        "description": "Money rapidly moving through multiple accounts",
        "indicators": ["high_velocity", "layering_pattern", "multiple_intermediaries"],
        "risk_weight": 0.85,
    },
    "phone_number_rotation": {
        "description": "Same scammer using multiple phone numbers",
        "indicators": ["shared_device", "shared_account", "temporal_proximity"],
        "risk_weight": 0.80,
    },
    "website_based_fraud": {
        "description": "Fraudulent websites collecting payments",
        "indicators": ["fake_ecommerce", "phishing_page", "payment_to_mules"],
        "risk_weight": 0.90,
    },
    "social_media_pig_butchering": {
        "description": "Romance/investment scams via social media",
        "indicators": ["social_contact", "gradual_trust", "large_final_payment"],
        "risk_weight": 0.95,
    },
    "sim_swap_takeover": {
        "description": "SIM swap followed by account takeover",
        "indicators": ["device_change", "rapid_password_reset", "large_transfer"],
        "risk_weight": 0.90,
    },
    "mule_network_recruitment": {
        "description": "Network of mule accounts consolidating funds",
        "indicators": ["many_to_one", "layering", "cashout_pattern"],
        "risk_weight": 0.85,
    },
}


class ScamCampaignDetector:
    def __init__(self):
        self.campaigns: List[Dict[str, Any]] = []
        self._load()

    def _load(self):
        if os.path.exists(CAMPAIGN_STORAGE):
            try:
                with open(CAMPAIGN_STORAGE) as f:
                    self.campaigns = json.load(f)
                    logger.info("campaigns_loaded", count=len(self.campaigns))
            except Exception as e:
                logger.warning("campaigns_load_failed", error=str(e))

    def _save(self):
        os.makedirs(os.path.dirname(CAMPAIGN_STORAGE), exist_ok=True)
        with open(CAMPAIGN_STORAGE, "w") as f:
            json.dump(self.campaigns, f, indent=2)

    def detect_campaigns(self, transactions: List[Dict[str, Any]] = None,
                         entities: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        detected = []

        if advanced_graph_analyzer.is_loaded:
            graph_campaigns = advanced_graph_analyzer.detect_scam_campaigns()
            detected.extend(graph_campaigns)

        if transactions:
            velocity_campaigns = self._detect_velocity_patterns(transactions)
            detected.extend(velocity_campaigns)

            account_network = self._detect_account_networks(transactions)
            detected.extend(account_network)

        if entities:
            cross_entity = self._detect_cross_entity_campaigns(entities)
            detected.extend(cross_entity)

        self.campaigns.extend(detected)
        self._save()
        return detected

    def _detect_velocity_patterns(self, transactions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        campaigns = []
        account_times: Dict[str, List[datetime]] = defaultdict(list)

        for tx in transactions:
            ts = tx.get("created_at") or tx.get("timestamp")
            if ts:
                if isinstance(ts, str):
                    try:
                        ts = datetime.fromisoformat(ts)
                    except ValueError:
                        continue
                account_times[tx.get("sender_account", "")].append(ts)
                account_times[tx.get("receiver_account", "")].append(ts)

        for account, times in account_times.items():
            if len(times) < 5:
                continue
            times.sort()
            time_diffs = [(times[i + 1] - times[i]).total_seconds() for i in range(len(times) - 1)]
            if time_diffs and min(time_diffs) < 60:
                campaigns.append({
                    "campaign_id": f"VEL-{account[:8]}",
                    "type": "rapid_money_movement",
                    "pattern": CAMPAIGN_PATTERNS["rapid_money_movement"]["description"],
                    "confidence": min(len(times) / 50, 0.95),
                    "entities": [account],
                    "entity_count": len(times),
                    "time_window_seconds": max(time_diffs) if time_diffs else 0,
                    "detected_at": datetime.utcnow().isoformat(),
                    "risk_score": CAMPAIGN_PATTERNS["rapid_money_movement"]["risk_weight"],
                })

        return campaigns

    def _detect_account_networks(self, transactions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        campaigns = []
        shared_device_map: Dict[str, List[str]] = defaultdict(list)
        shared_ip_map: Dict[str, List[str]] = defaultdict(list)

        for tx in transactions:
            device = tx.get("device_fingerprint")
            if device:
                shared_device_map[device].append(tx.get("sender_account", ""))
                shared_device_map[device].append(tx.get("receiver_account", ""))

            ip = tx.get("ip_address")
            if ip:
                shared_ip_map[ip].append(tx.get("sender_account", ""))

        for device_id, accounts in shared_device_map.items():
            unique_accounts = list(set(accounts))
            if len(unique_accounts) >= 3:
                campaigns.append({
                    "campaign_id": f"DEV-{device_id[:8]}",
                    "type": "phone_number_rotation",
                    "pattern": CAMPAIGN_PATTERNS["phone_number_rotation"]["description"],
                    "confidence": min(len(unique_accounts) / 10, 0.90),
                    "entities": unique_accounts[:20],
                    "shared_resource": f"device:{device_id}",
                    "entity_count": len(unique_accounts),
                    "detected_at": datetime.utcnow().isoformat(),
                    "risk_score": CAMPAIGN_PATTERNS["phone_number_rotation"]["risk_weight"],
                })

        return campaigns

    def _detect_cross_entity_campaigns(self, entities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        campaigns = []
        website_accounts: Dict[str, List[str]] = defaultdict(list)
        social_accounts: Dict[str, List[str]] = defaultdict(list)
        phone_accounts: Dict[str, List[str]] = defaultdict(list)

        for entity in entities:
            etype = entity.get("type") or entity.get("entity_type", "")
            eid = entity.get("id") or entity.get("external_id", "")
            connected = entity.get("connected_entities", [])

            if etype == "website":
                for conn in connected:
                    website_accounts[eid].append(conn)
            elif etype == "social_media":
                for conn in connected:
                    social_accounts[eid].append(conn)
            elif etype in ("phone", "phone_number"):
                for conn in connected:
                    phone_accounts[eid].append(conn)

            if etype == "website" and len(connected) >= 3:
                campaigns.append({
                    "campaign_id": f"WEB-{eid[:8]}",
                    "type": "website_based_fraud",
                    "pattern": CAMPAIGN_PATTERNS["website_based_fraud"]["description"],
                    "confidence": 0.7,
                    "entities": connected[:20],
                    "focal_entity": f"website:{eid}",
                    "entity_count": len(connected),
                    "detected_at": datetime.utcnow().isoformat(),
                    "risk_score": CAMPAIGN_PATTERNS["website_based_fraud"]["risk_weight"],
                })

        return campaigns

    def get_active_campaigns(self,
                             min_confidence: float = 0.5,
                             max_age_hours: int = 72,
                             limit: int = 20) -> List[Dict[str, Any]]:
        cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)
        active = []
        for c in self.campaigns:
            detected_at = c.get("detected_at")
            if detected_at:
                if isinstance(detected_at, str):
                    try:
                        detected_at = datetime.fromisoformat(detected_at)
                    except ValueError:
                        continue
                if detected_at < cutoff:
                    continue
            if c.get("confidence", 0) >= min_confidence:
                active.append(c)

        active.sort(key=lambda c: c.get("risk_score", 0) * c.get("confidence", 0), reverse=True)
        return active[:limit]

    def get_campaign_summary(self) -> Dict[str, Any]:
        by_type = Counter(c.get("type", "unknown") for c in self.campaigns)
        total_entities = sum(c.get("entity_count", 0) for c in self.campaigns)

        return {
            "total_campaigns": len(self.campaigns),
            "active_campaigns": len(self.get_active_campaigns()),
            "by_pattern": dict(by_type.most_common()),
            "total_entities_involved": total_entities,
            "avg_risk_score": round(
                sum(c.get("risk_score", 0) for c in self.campaigns) / max(len(self.campaigns), 1), 4
            ),
        }


scam_campaign_detector = ScamCampaignDetector()
