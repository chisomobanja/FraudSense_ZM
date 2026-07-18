import os
import re
import json
import time
from typing import Dict, Any, List, Optional, Set
from urllib.parse import urlparse
from dataclasses import dataclass, field
from datetime import datetime
import structlog

logger = structlog.get_logger()

OSINT_STORAGE_PATH = os.path.join(os.environ.get("ML_MODELS_PATH", "/app/ml_models"), "osint_cache.json")


@dataclass
class OSINTFinding:
    source: str
    entity_type: str
    entity_value: str
    finding_type: str
    content: str
    confidence: float
    related_entities: List[Dict[str, str]] = field(default_factory=list)
    url: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())


class OSINTHarvester:
    def __init__(self):
        self.cache: Dict[str, Any] = {}
        self.findings: List[OSINTFinding] = []
        self._load_cache()

    def _load_cache(self):
        if os.path.exists(OSINT_STORAGE_PATH):
            try:
                with open(OSINT_STORAGE_PATH) as f:
                    data = json.load(f)
                    self.cache = data.get("cache", {})
                    logger.info("osint_cache_loaded", entries=len(self.cache))
            except Exception as e:
                logger.warning("osint_cache_load_failed", error=str(e))

    def _save_cache(self):
        os.makedirs(os.path.dirname(OSINT_STORAGE_PATH), exist_ok=True)
        with open(OSINT_STORAGE_PATH, "w") as f:
            json.dump({"cache": self.cache}, f, indent=2)

    def harvest_phone_number(self, phone: str) -> OSINTFinding:
        patterns = self._get_phone_patterns(phone)
        related = self._extract_related_entities(phone)

        finding = OSINTFinding(
            source="osint_harvester",
            entity_type="phone_number",
            entity_value=phone,
            finding_type="phone_intelligence",
            content=f"Phone {phone} linked to {len(related)} related entities",
            confidence=0.5,
            related_entities=related,
        )
        self.findings.append(finding)

        canonical = self._canonicalize_phone(phone)
        self.cache[f"phone:{canonical}"] = {
            "last_checked": datetime.utcnow().isoformat(),
            "patterns": patterns,
            "related_count": len(related),
        }
        self._save_cache()
        return finding

    def harvest_website(self, url: str) -> OSINTFinding:
        parsed = urlparse(url if url.startswith("http") else f"https://{url}")
        domain = parsed.netloc or parsed.path

        related = self._extract_website_entities(domain)

        finding = OSINTFinding(
            source="osint_harvester",
            entity_type="website",
            entity_value=domain,
            finding_type="website_intelligence",
            content=f"Domain {domain} - {len(related)} related entities found",
            confidence=0.4,
            related_entities=related,
            url=f"https://{domain}",
        )
        self.findings.append(finding)

        self.cache[f"website:{domain}"] = {
            "last_checked": datetime.utcnow().isoformat(),
            "related_count": len(related),
        }
        self._save_cache()
        return finding

    def harvest_social_media(self, handle: str, platform: str = "unknown") -> OSINTFinding:
        finding = OSINTFinding(
            source="osint_harvester",
            entity_type="social_media",
            entity_value=handle,
            finding_type="social_intelligence",
            content=f"Social media profile {handle} on {platform}",
            confidence=0.3,
            url=f"https://{platform}.com/{handle.lstrip('@')}" if platform != "unknown" else None,
        )
        self.findings.append(finding)

        canonical_key = f"social:{platform}:{handle.lower()}"
        self.cache[canonical_key] = {
            "last_checked": datetime.utcnow().isoformat(),
            "platform": platform,
        }
        self._save_cache()
        return finding

    def harvest_email(self, email: str) -> OSINTFinding:
        domain = email.split("@")[-1] if "@" in email else ""

        related = []
        if domain:
            related.append({
                "entity_type": "website",
                "entity_value": domain,
                "relationship": "uses_domain",
                "confidence": 0.8,
            })

        finding = OSINTFinding(
            source="osint_harvester",
            entity_type="email",
            entity_value=email,
            finding_type="email_intelligence",
            content=f"Email {email} - domain: {domain}, {len(related)} related entities",
            confidence=0.4,
            related_entities=related,
        )
        self.findings.append(finding)

        self.cache[f"email:{email}"] = {
            "last_checked": datetime.utcnow().isoformat(),
            "domain": domain,
        }
        self._save_cache()
        return finding

    def harvest_crypto_wallet(self, wallet: str) -> OSINTFinding:
        finding = OSINTFinding(
            source="osint_harvester",
            entity_type="crypto_wallet",
            entity_value=wallet,
            finding_type="crypto_intelligence",
            content=f"Cryptocurrency wallet {wallet[:12]}...",
            confidence=0.2,
        )
        self.findings.append(finding)

        self.cache[f"crypto:{wallet[:20]}"] = {
            "last_checked": datetime.utcnow().isoformat(),
        }
        self._save_cache()
        return finding

    def harvest_device(self, device_id: str) -> OSINTFinding:
        finding = OSINTFinding(
            source="osint_harvester",
            entity_type="device",
            entity_value=device_id,
            finding_type="device_intelligence",
            content=f"Device identifier {device_id[:16]}...",
            confidence=0.3,
        )
        self.findings.append(finding)
        return finding

    def _get_phone_patterns(self, phone: str) -> List[str]:
        patterns = []
        digits = re.sub(r"\D", "", phone)
        if len(digits) >= 6:
            patterns.append(f"Numbers starting with {digits[:5]}***")
        return patterns

    def _extract_related_entities(self, phone: str) -> List[Dict[str, str]]:
        related = []
        digits = re.sub(r"\D", "", phone)
        platform = self._detect_phone_platform(phone)
        if platform:
            related.append({
                "entity_type": "organization",
                "entity_value": platform,
                "relationship": "registered_with",
                "confidence": 0.6,
            })
        return related

    def _extract_website_entities(self, domain: str) -> List[Dict[str, str]]:
        related = []
        parts = domain.split(".")
        if len(parts) >= 2:
            registrar = f"{parts[-2]}.{parts[-1]}"
            related.append({
                "entity_type": "organization",
                "entity_value": registrar,
                "relationship": "registered_under",
                "confidence": 0.3,
            })
        return related

    def _detect_phone_platform(self, phone: str) -> Optional[str]:
        digits = re.sub(r"\D", "", phone)
        if len(digits) >= 3:
            prefix = digits[-9:-6] if len(digits) >= 9 else digits[:3]
            mtn_prefixes = {"97", "95", "96", "99"}
            airtel_prefixes = {"98", "94", "93", "92"}
            zamtel_prefixes = {"96", "90", "91"}
            if prefix[:2] in mtn_prefixes:
                return "MTN Zambia"
            elif prefix[:2] in airtel_prefixes:
                return "Airtel Zambia"
            elif prefix[:2] in zamtel_prefixes:
                return "Zamtel"
        return None

    def _canonicalize_phone(self, phone: str) -> str:
        digits = re.sub(r"\D", "", phone)
        if digits.startswith("260"):
            digits = "0" + digits[3:]
        if len(digits) == 9:
            digits = "0" + digits
        return digits

    def cross_reference(self, entity_type: str, entity_value: str) -> List[OSINTFinding]:
        results = []
        for finding in self.findings:
            if finding.entity_type == entity_type and finding.entity_value == entity_value:
                results.append(finding)
            for rel in finding.related_entities:
                if rel.get("entity_type") == entity_type and rel.get("entity_value") == entity_value:
                    results.append(finding)
        return results

    def get_cached(self, entity_type: str, entity_value: str) -> Optional[Dict[str, Any]]:
        if entity_type == "phone_number":
            return self.cache.get(f"phone:{self._canonicalize_phone(entity_value)}")
        return self.cache.get(f"{entity_type}:{entity_value}")

    def enrich_report(self, entity_type: str, entity_value: str) -> Dict[str, Any]:
        cached = self.get_cached(entity_type, entity_value)
        if cached:
            return {"cached": True, "data": cached}

        harvesters = {
            "phone_number": self.harvest_phone_number,
            "website": self.harvest_website,
            "social_media": lambda v: self.harvest_social_media(v, "unknown"),
            "email": self.harvest_email,
            "crypto_wallet": self.harvest_crypto_wallet,
            "device": self.harvest_device,
        }
        harvester = harvesters.get(entity_type)
        if harvester:
            finding = harvester(entity_value)
            return {"cached": False, "finding": finding}

        return {"cached": False, "error": f"No harvester for {entity_type}"}


osint_harvester = OSINTHarvester()
