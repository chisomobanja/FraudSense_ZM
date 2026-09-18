import ssl
import socket
import structlog
import re
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Tuple, Optional
from urllib.parse import urlparse

from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead_intelligence import (
    LeadInvestigation, LeadFinding, InputType, RiskLevel, FindingStatus,
)
from app.models.community import ScamReport, ReportStatus
from app.config import settings
from app.services.phone_verification_service import phone_verification_service
from app.services import photo_similarity_service

logger = structlog.get_logger()

CHECK_ORDER = [
    "whois", "ssl", "company_registry", "email_breach",
    "phone_carrier", "person_verification", "website_reputation", "hosting_intel",
]

CHECK_LABELS = {
    "whois": "Domain Registration (WHOIS)",
    "ssl": "SSL Certificate",
    "company_registry": "Company Verification",
    "email_breach": "Email Breach Database",
    "phone_carrier": "Phone Carrier & Scam Reports",
    "person_verification": "Person Verification",
    "website_reputation": "Website Reputation",
    "hosting_intel": "Hosting Intelligence",
}


class LeadIntelligenceService:

    async def investigate(
        self, input_type: str, input_value: str, db: AsyncSession, user_id: str | None = None,
    ) -> LeadInvestigation:
        raw_value = input_value.strip()
        normalized, actual_type = self._normalize(raw_value, input_type)

        investigation = LeadInvestigation(
            input_type=actual_type,
            input_value=raw_value,
            normalized_value=normalized,
            created_by=user_id,
        )
        db.add(investigation)
        await db.flush()

        findings = await self._run_checks(actual_type, normalized, raw_value, db)
        for f in findings:
            f.investigation_id = investigation.id
            db.add(f)
        await db.flush()

        self._update_investigation(investigation, findings)
        investigation.completed = True
        investigation.completed_at = datetime.utcnow()
        await db.flush()
        return investigation

    async def verify_borrower(
        self,
        payload: Dict[str, Any],
        db: AsyncSession,
        user_id: str | None = None,
        photo_path: str | None = None,
    ) -> Dict[str, Any]:
        """Pre-disbursement borrower verification for lenders.

        This is intentionally decision-oriented: it combines identity, phone,
        email, employer/company, domain, community-intel, and OSINT checks into
        an approve/review/decline recommendation before a lender releases funds.
        """
        borrower_name = str(payload.get("full_name") or "").strip()
        phone = str(payload.get("phone") or "").strip()
        email = str(payload.get("email") or "").strip()
        national_id = str(payload.get("national_id") or "").strip()
        employer = str(payload.get("employer") or payload.get("company") or "").strip()
        website = str(payload.get("website") or payload.get("domain") or "").strip()
        requested_amount = self._safe_float(payload.get("requested_amount"))
        monthly_income = self._safe_float(payload.get("monthly_income"))

        phone_digits = re.sub(r"\D", "", phone) if phone else ""
        id_digits = re.sub(r"\D", "", national_id) if national_id else ""
        email_norm = email.strip().lower() if email else ""

        checks: List[LeadFinding] = []
        if borrower_name:
            normalized, _ = self._normalize(borrower_name, "person")
            checks.extend(self._check_person_verification(normalized))
        if phone:
            normalized, _ = self._normalize(phone, "phone")
            checks.extend(await self._run_checks(InputType.PHONE, normalized, phone, db))
        if email:
            normalized, _ = self._normalize(email, "email")
            checks.extend(await self._run_checks(InputType.EMAIL, normalized, email, db))
        if employer:
            normalized, _ = self._normalize(employer, "company")
            checks.extend(await self._run_checks(InputType.COMPANY, normalized, employer, db))
        if website:
            normalized, _ = self._normalize(website, "domain")
            checks.extend(await self._run_checks(InputType.DOMAIN, normalized, website, db))

        checks.extend(self._check_national_id_presence(national_id))
        checks.extend(self._check_affordability(requested_amount, monthly_income))
        checks.extend(await self._check_application_velocity(phone_digits, id_digits, email_norm, db))

        phone_id_token = str(payload.get("phone_id_token") or "").strip()
        phone_verified = False
        if phone_id_token and phone:
            otp_finding, phone_verified = await self._check_phone_otp(phone_id_token, phone)
            checks.append(otp_finding)

        primary_value = borrower_name or phone or email or employer or "borrower"
        investigation = LeadInvestigation(
            input_type=InputType.PERSON if borrower_name else InputType.PHONE if phone else InputType.EMAIL,
            input_value=primary_value,
            normalized_value=primary_value.lower(),
            subject_phone=phone_digits or None,
            subject_national_id=id_digits or None,
            subject_email=email_norm or None,
            subject_name=borrower_name or None,
            photo_path=photo_path,
            created_by=user_id,
        )
        db.add(investigation)
        await db.flush()

        photo_reused = False
        if photo_path:
            photo_findings, photo_hash = await photo_similarity_service.check_photo_reuse(
                photo_path, investigation.id, db,
            )
            checks.extend(photo_findings)
            if photo_hash:
                investigation.photo_hash = photo_hash
            photo_reused = any(
                f.check_type == "photo_reuse" and f.status in (FindingStatus.WARNING, FindingStatus.CRITICAL)
                for f in photo_findings
            )

        for finding in checks:
            finding.investigation_id = investigation.id
            db.add(finding)
        await db.flush()
        self._update_investigation(investigation, checks)
        investigation.completed = True
        investigation.completed_at = datetime.utcnow()
        await db.flush()

        risk_score = investigation.overall_score
        identity_confidence = self._identity_confidence(
            checks, bool(borrower_name), bool(phone), bool(national_id), phone_verified,
        )
        decision = self._borrower_decision(risk_score, identity_confidence, checks, bool(phone), bool(national_id))
        reasons = self._decision_reasons(checks, identity_confidence, requested_amount, monthly_income)

        return {
            "verification_id": investigation.id,
            "decision": decision,
            "risk_score": risk_score,
            "identity_confidence": identity_confidence,
            "borrower": {
                "full_name": borrower_name or None,
                "phone": phone or None,
                "email": email or None,
                "national_id_present": bool(national_id),
                "employer": employer or None,
                "website": website or None,
                "requested_amount": requested_amount,
                "monthly_income": monthly_income,
                "phone_verified": phone_verified,
                "photo_submitted": bool(photo_path),
                "photo_reused": photo_reused,
            },
            "summary": investigation.summary,
            "reasons": reasons,
            "recommended_controls": self._recommended_controls(decision, checks),
            "osint_sources_used": sorted({f.source for f in checks if f.source}),
            "findings": [self._finding_to_dict(f) for f in checks],
            "known_limitations": self._known_limitations(bool(photo_path)),
            "created_at": investigation.created_at.isoformat() if investigation.created_at else None,
        }

    def _known_limitations(self, photo_submitted: bool = False) -> List[str]:
        limitations = []
        if not phone_verification_service.is_enabled():
            limitations.append(
                "Phone ownership is not verified: nothing confirms the applicant actually controls the "
                "submitted phone number (OTP verification is not enabled on this deployment)."
            )
        if photo_submitted:
            limitations.append(
                "Photo matching only checks against photos previously submitted to FraudSense itself (borrower "
                "verification and deep search share the same photo history) -- it does NOT search the wider "
                "internet and does NOT perform facial recognition or identity matching, only whether the same "
                "image file was seen before."
            )
        limitations.extend([
            "No mobile-money wallet name-match: the claimed name is not confirmed against the MTN MoMo / "
            "Airtel Money account registered to this phone number (requires a telco/aggregator KYC API).",
            "No SIM-swap or recent-porting signal for this phone number.",
            "No PACRA or NRC registry lookup: identity and company checks below are format/presence "
            "checks and internal scam-report matches only, not confirmed against an official registry.",
            "This is a decision-support recommendation, not a guarantee -- keep a human reviewer in the "
            "loop, especially for first-time or high-value borrowers.",
        ])
        return limitations

    def _normalize(self, value: str, input_type: str) -> Tuple[str, InputType]:
        if input_type == "domain":
            parsed = urlparse(value if "://" in value else f"https://{value}")
            domain = parsed.netloc.lower() or parsed.path.lower()
            domain = re.sub(r"^www\.", "", domain)
            return domain, InputType.DOMAIN

        if input_type == "company":
            return value.strip().upper(), InputType.COMPANY

        if input_type == "phone":
            digits = re.sub(r"\D", "", value)
            return digits, InputType.PHONE

        if input_type == "email":
            return value.strip().lower(), InputType.EMAIL

        if input_type == "person":
            return value.strip().title(), InputType.PERSON

        return value.strip(), InputType(input_type)

    async def _run_checks(
        self, input_type: InputType, normalized: str, raw: str, db: AsyncSession,
    ) -> List[LeadFinding]:
        findings: List[LeadFinding] = []

        if input_type == InputType.DOMAIN:
            findings.extend(self._check_whois(normalized))
            findings.extend(self._check_ssl(normalized))
            findings.extend(self._check_website_reputation(normalized))
            findings.extend(self._check_hosting(normalized))
            findings.extend(await self._check_email_from_domain(normalized, db))
            findings.extend(await self._check_company_from_domain(normalized, db))

        elif input_type == InputType.COMPANY:
            findings.extend(await self._check_company_registry(normalized, raw, db))
            findings.extend(self._check_company_domain(normalized))

        elif input_type == InputType.PHONE:
            findings.extend(self._check_phone_carrier(normalized))
            findings.extend(await self._check_phone_scam_db(normalized, db))

        elif input_type == InputType.EMAIL:
            findings.append(self._check_email_domain(normalized))
            findings.extend(self._check_email_breach(normalized))
            findings.extend(await self._check_email_scam_db(normalized, db))

        elif input_type == InputType.PERSON:
            findings.extend(self._check_person_verification(normalized))

        return findings

    def _check_whois(self, domain: str) -> List[LeadFinding]:
        findings = []
        try:
            import whois
            w = whois.whois(domain)
            creation = w.creation_date
            if isinstance(creation, list):
                creation = creation[0]

            if creation:
                age_days = (datetime.utcnow() - creation).days
                registrar = w.registrar or "Unknown"
                name_servers = w.name_servers or []
                org = w.org or w.name or None

                if age_days < settings.LEAD_DOMAIN_AGE_CRITICAL_DAYS:
                    findings.append(LeadFinding(
                        check_type="whois", status=FindingStatus.CRITICAL,
                        title=f"Domain registered only {age_days} days ago",
                        description=f"Domain {domain} was registered {age_days} days ago. Scam domains are typically <30 days old.",
                        score_impact=-0.35, source="WHOIS", occurred_at=creation,
                        details={"domain": domain, "age_days": age_days, "registrar": registrar, "org": org},
                    ))
                elif age_days < settings.LEAD_DOMAIN_AGE_WARNING_DAYS:
                    findings.append(LeadFinding(
                        check_type="whois", status=FindingStatus.WARNING,
                        title=f"Domain registered {age_days} days ago (relatively new)",
                        description=f"Domain {domain} was registered {age_days} days ago.",
                        score_impact=-0.15, source="WHOIS", occurred_at=creation,
                        details={"domain": domain, "age_days": age_days, "registrar": registrar, "org": org},
                    ))
                else:
                    findings.append(LeadFinding(
                        check_type="whois", status=FindingStatus.CLEAN,
                        title=f"Domain registered {age_days} days ago (established)",
                        description=f"Domain {domain} has been registered for {age_days} days, which is consistent with legitimate businesses.",
                        score_impact=0.1, source="WHOIS", occurred_at=creation,
                        details={"domain": domain, "age_days": age_days, "registrar": registrar, "org": org},
                    ))

                if w.registrar and w.registrar.lower() in ("whoisguard protected", "whois privacy", "privacy protect"):
                    findings.append(LeadFinding(
                        check_type="whois", status=FindingStatus.WARNING,
                        title="WHOIS registrant is privacy-protected",
                        description="The domain registrant uses a privacy/proxy service, which is common but also used by scammers to hide identity.",
                        score_impact=-0.1, source="WHOIS",
                        details={"domain": domain, "registrar": w.registrar},
                    ))
            else:
                findings.append(LeadFinding(
                    check_type="whois", status=FindingStatus.INFO,
                    title="WHOIS data available but no creation date",
                    description=f"WHOIS lookup succeeded for {domain} but creation date was not found.",
                    score_impact=0.0, source="WHOIS",
                    details={"domain": domain, "registrar": getattr(w, "registrar", None)},
                ))
        except ImportError:
            findings.append(LeadFinding(
                check_type="whois", status=FindingStatus.INFO,
                title="WHOIS lookup unavailable (python-whois not installed)",
                description="Install python-whois for domain registration intelligence.",
                score_impact=0.0, source="WHOIS",
            ))
        except Exception as e:
            findings.append(LeadFinding(
                check_type="whois", status=FindingStatus.WARNING,
                title=f"WHOIS lookup failed: {str(e)[:80]}",
                description=f"Could not retrieve WHOIS data for {domain}. This may indicate the domain does not exist.",
                score_impact=-0.05, source="WHOIS",
                details={"domain": domain, "error": str(e)[:200]},
            ))
        return findings

    def _check_ssl(self, domain: str) -> List[LeadFinding]:
        findings = []
        try:
            ctx = ssl.create_default_context()
            with socket.create_connection((domain, 443), timeout=10) as sock:
                with ctx.wrap_socket(sock, server_hostname=domain) as ssock:
                    cert = ssock.getpeercert()
                    issuer = dict(x[0] for x in cert.get("issuer", []))
                    subject = dict(x[0] for x in cert.get("subject", []))
                    org = subject.get("organizationName", "N/A")
                    expiry_str = cert.get("notAfter", "")
                    expiry = datetime.strptime(expiry_str, "%b %d %H:%M:%S %Y %Z") if expiry_str else None

                    now = datetime.utcnow()
                    if expiry and expiry < now:
                        findings.append(LeadFinding(
                            check_type="ssl", status=FindingStatus.CRITICAL,
                            title="SSL certificate is expired",
                            description=f"SSL certificate for {domain} expired {expiry.strftime('%Y-%m-%d')}. Scam sites often let certificates lapse.",
                            score_impact=-0.25, source="SSL Check", occurred_at=expiry,
                            details={"domain": domain, "expiry": str(expiry), "issuer": issuer, "org": org},
                        ))
                    elif expiry and (expiry - now).days < 30:
                        findings.append(LeadFinding(
                            check_type="ssl", status=FindingStatus.WARNING,
                            title=f"SSL certificate expires soon ({expiry.strftime('%Y-%m-%d')})",
                            description=f"SSL certificate for {domain} expires in {(expiry - now).days} days.",
                            score_impact=-0.05, source="SSL Check", occurred_at=expiry,
                            details={"domain": domain, "expiry": str(expiry), "issuer": issuer, "org": org},
                        ))
                    else:
                        findings.append(LeadFinding(
                            check_type="ssl", status=FindingStatus.CLEAN,
                            title="Valid SSL certificate found",
                            description=f"SSL certificate issued to {org}, expires {expiry.strftime('%Y-%m-%d') if expiry else 'N/A'}.",
                            score_impact=0.15, source="SSL Check", occurred_at=expiry,
                            details={"domain": domain, "expiry": str(expiry) if expiry else None, "issuer": issuer, "org": org},
                        ))
        except (socket.timeout, ConnectionRefusedError, ssl.SSLCertVerificationError, OSError):
            findings.append(LeadFinding(
                check_type="ssl", status=FindingStatus.CRITICAL,
                title="No SSL certificate or connection refused",
                description=f"Could not establish HTTPS connection to {domain}. Legitimate business sites always have valid SSL.",
                score_impact=-0.3, source="SSL Check",
                details={"domain": domain},
            ))
        except Exception as e:
            findings.append(LeadFinding(
                check_type="ssl", status=FindingStatus.INFO,
                title=f"SSL check: {str(e)[:80]}",
                score_impact=0.0, source="SSL Check",
                details={"domain": domain, "error": str(e)[:200]},
            ))
        return findings

    def _check_website_reputation(self, domain: str) -> List[LeadFinding]:
        findings = []
        api_key = settings.VIRUSTOTAL_API_KEY
        if api_key:
            try:
                import httpx
                resp = httpx.get(
                    f"https://www.virustotal.com/api/v3/domains/{domain}",
                    headers={"x-apikey": api_key}, timeout=15,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    stats = data.get("data", {}).get("attributes", {}).get("last_analysis_stats", {})
                    malicious = stats.get("malicious", 0)
                    suspicious = stats.get("suspicious", 0)
                    if malicious > 0 or suspicious > 0:
                        findings.append(LeadFinding(
                            check_type="website_reputation", status=FindingStatus.CRITICAL,
                            title=f"VirusTotal: {malicious} malicious + {suspicious} suspicious detections",
                            description=f"Domain {domain} flagged by {malicious} vendors as malicious and {suspicious} as suspicious on VirusTotal.",
                            score_impact=-0.4, source="VirusTotal",
                            source_url=f"https://www.virustotal.com/gui/domain/{domain}",
                            details={"domain": domain, "malicious": malicious, "suspicious": suspicious, "total": stats},
                        ))
                    else:
                        findings.append(LeadFinding(
                            check_type="website_reputation", status=FindingStatus.CLEAN,
                            title="VirusTotal: No malicious detections",
                            description=f"Domain {domain} is clean on VirusTotal (0 malicious engines).",
                            score_impact=0.1, source="VirusTotal",
                            source_url=f"https://www.virustotal.com/gui/domain/{domain}",
                            details={"domain": domain, "stats": stats},
                        ))
                else:
                    findings.append(LeadFinding(
                        check_type="website_reputation", status=FindingStatus.INFO,
                        title=f"VirusTotal returned status {resp.status_code}",
                        score_impact=0.0, source="VirusTotal",
                    ))
            except Exception as e:
                logger.warning("vt_check_failed", domain=domain, error=str(e))
                findings.append(LeadFinding(
                    check_type="website_reputation", status=FindingStatus.INFO,
                    title=f"VirusTotal check failed: {str(e)[:60]}",
                    score_impact=0.0, source="VirusTotal",
                ))
        else:
            findings.append(LeadFinding(
                check_type="website_reputation", status=FindingStatus.INFO,
                title="VirusTotal check skipped (no API key)",
                description="Set VIRUSTOTAL_API_KEY for malware scanning. Using cached/reputation data.",
                score_impact=0.0, source="VirusTotal",
            ))

        scam_key = settings.SCAMADVISER_API_KEY
        if scam_key:
            try:
                import httpx
                resp = httpx.get(
                    f"https://www.scamadviser.com/api/v1/check/{domain}",
                    params={"apiKey": scam_key}, timeout=15,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    risk = data.get("risk_score", 50)
                    if risk > 70:
                        findings.append(LeadFinding(
                            check_type="website_reputation", status=FindingStatus.CRITICAL,
                            title=f"Scamadviser: High risk score ({risk}/100)",
                            description=f"Scamadviser rates {domain} as high risk (score: {risk}/100).",
                            score_impact=-0.3, source="Scamadviser",
                            source_url=f"https://www.scamadviser.com/check-website/{domain}",
                            details={"domain": domain, "risk_score": risk},
                        ))
                    elif risk > 40:
                        findings.append(LeadFinding(
                            check_type="website_reputation", status=FindingStatus.WARNING,
                            title=f"Scamadviser: Medium risk score ({risk}/100)",
                            description=f"Scamadviser rates {domain} as moderate risk.",
                            score_impact=-0.1, source="Scamadviser",
                            source_url=f"https://www.scamadviser.com/check-website/{domain}",
                            details={"domain": domain, "risk_score": risk},
                        ))
                    else:
                        findings.append(LeadFinding(
                            check_type="website_reputation", status=FindingStatus.CLEAN,
                            title=f"Scamadviser: Low risk score ({risk}/100)",
                            score_impact=0.05, source="Scamadviser",
                            details={"domain": domain, "risk_score": risk},
                        ))
            except Exception as e:
                logger.warning("scamadviser_check_failed", domain=domain, error=str(e))

        return findings

    def _check_hosting(self, domain: str) -> List[LeadFinding]:
        findings = []
        try:
            ip = socket.gethostbyname(domain)
            findings.append(LeadFinding(
                check_type="hosting_intel", status=FindingStatus.INFO,
                title=f"IP address: {ip}",
                score_impact=0.0, source="DNS Lookup",
                details={"domain": domain, "ip": ip},
            ))

            if ip.startswith(("10.", "172.16.", "192.168.", "127.")):
                findings.append(LeadFinding(
                    check_type="hosting_intel", status=FindingStatus.WARNING,
                    title="Domain resolves to private/internal IP",
                    description=f"{domain} resolves to {ip}, which is a private/internal IP address. Legitimate public websites should not resolve to private IPs.",
                    score_impact=-0.2, source="DNS Lookup",
                    details={"domain": domain, "ip": ip},
                ))
                return findings

            try:
                import ipaddress
                ip_obj = ipaddress.ip_address(ip)
                if ip_obj.is_global:
                    asn_info = self._get_asn_info(ip)
                    if asn_info:
                        is_residential = any(kw in asn_info.lower() for kw in
                            ("residential", "home", "broadband", "dsl", "cable"))
                        findings.append(LeadFinding(
                            check_type="hosting_intel", status=FindingStatus.CRITICAL if is_residential else FindingStatus.CLEAN,
                            title=f"Hosting: {'Residential IP' if is_residential else asn_info[:80]}",
                            description=f"Domain {domain} hosted on {'a residential/broadband connection' if is_residential else asn_info}. "
                                        f"{'Legitimate businesses use data center or cloud hosting.' if is_residential else ''}",
                            score_impact=-0.25 if is_residential else 0.1,
                            source="IP Geolocation / ASN",
                            details={"domain": domain, "ip": ip, "asn": asn_info, "is_residential": is_residential},
                        ))
            except ImportError:
                pass

            shodan_key = settings.SHODAN_API_KEY
            if shodan_key:
                try:
                    import httpx
                    resp = httpx.get(
                        f"https://api.shodan.io/shodan/host/{ip}",
                        params={"key": shodan_key}, timeout=15,
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        ports = data.get("ports", [])
                        vulns = data.get("vulnerabilities", [])
                        if vulns:
                            findings.append(LeadFinding(
                                check_type="hosting_intel", status=FindingStatus.WARNING,
                                title=f"Shodan: {len(vulns)} vulnerabilities detected on host",
                                description=f"IP {ip} has {len(vulns)} known vulnerabilities.",
                                score_impact=-0.1, source="Shodan",
                                source_url=f"https://www.shodan.io/host/{ip}",
                                details={"ip": ip, "ports": ports, "vuln_count": len(vulns)},
                            ))
                except Exception as e:
                    logger.warning("shodan_check_failed", ip=ip, error=str(e))

        except socket.gaierror:
            findings.append(LeadFinding(
                check_type="hosting_intel", status=FindingStatus.CRITICAL,
                title="Domain does not resolve to any IP address",
                description=f"{domain} could not be resolved. The domain may not exist or DNS is misconfigured.",
                score_impact=-0.3, source="DNS Lookup",
                details={"domain": domain},
            ))
        return findings

    def _get_asn_info(self, ip: str) -> str | None:
        try:
            import httpx
            resp = httpx.get(f"https://ipinfo.io/{ip}/json", timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                org = data.get("org", "")
                hostname = data.get("hostname", "")
                city = data.get("city", "")
                country = data.get("country", "")
                parts = [org] if org else []
                if hostname:
                    parts.append(hostname)
                if city and country:
                    parts.append(f"{city}, {country}")
                return " | ".join(parts) if parts else None
        except Exception:
            pass
        return None

    async def _check_company_registry(self, normalized: str, raw: str, db: AsyncSession) -> List[LeadFinding]:
        findings = []
        company_name = raw.strip()

        findings.append(LeadFinding(
            check_type="company_registry", status=FindingStatus.INFO,
            title="Company registry check (PACRA stub)",
            description=f"PACRA (Zambia) business registry check for '{company_name}'. "
                        f"Full PACRA API integration requires provider partnership.",
            score_impact=0.0, source="PACRA (simulated)",
            details={"company_name": company_name},
        ))
        return findings

    async def _check_company_from_domain(self, domain: str, db: AsyncSession) -> List[LeadFinding]:
        return []

    def _check_company_domain(self, company_name: str) -> List[LeadFinding]:
        findings = []
        domain_guess = re.sub(r"[^a-z0-9]", "", company_name.lower().replace(" ", ""))
        if domain_guess:
            findings.append(LeadFinding(
                check_type="company_registry", status=FindingStatus.INFO,
                title=f"Suggested domain: {domain_guess}.com",
                description=f"You can run a domain investigation on {domain_guess}.com to verify the company's web presence.",
                score_impact=0.0, source="Company Analysis",
                details={"company": company_name, "suggested_domain": f"{domain_guess}.com"},
            ))
        return findings

    def _check_email_domain(self, email: str) -> LeadFinding:
        domain = email.split("@")[-1] if "@" in email else ""
        free_providers = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com",
                          "aol.com", "mail.com", "protonmail.com", "proton.me",
                          "yandex.com", "zoho.com", "gmx.com", "icloud.com",
                          "tutanota.com", "tempmail.com", "mailinator.com", "guerrillamail.com"}
        disposable_domains = {"tempmail.com", "mailinator.com", "guerrillamail.com",
                              "10minutemail.com", "throwaway.email", "yopmail.com",
                              "sharklasers.com", "trashmail.com", "mailnator.com"}

        if domain in disposable_domains:
            return LeadFinding(
                check_type="company_registry", status=FindingStatus.CRITICAL,
                title="Disposable email domain detected",
                description=f"'{domain}' is a known disposable/temporary email provider. Legitimate businesses use corporate email.",
                score_impact=-0.35, source="Email Analysis",
                details={"email": email, "domain": domain, "type": "disposable"},
            )
        if domain in free_providers:
            return LeadFinding(
                check_type="company_registry", status=FindingStatus.WARNING,
                title="Personal/free email domain (not corporate)",
                description=f"'{domain}' is a free email provider. Legitimate companies typically use their own domain.",
                score_impact=-0.15, source="Email Analysis",
                details={"email": email, "domain": domain, "type": "free"},
            )
        return LeadFinding(
            check_type="company_registry", status=FindingStatus.CLEAN,
            title=f"Custom email domain: {domain}",
            description=f"Email uses a custom domain ({domain}), which is consistent with legitimate business communications.",
            score_impact=0.1, source="Email Analysis",
            details={"email": email, "domain": domain, "type": "custom"},
        )

    def _check_email_breach(self, email: str) -> List[LeadFinding]:
        findings = []
        api_key = settings.HIBP_API_KEY
        if api_key:
            try:
                import httpx
                resp = httpx.get(
                    f"https://haveibeenpwned.com/api/v3/breachedaccount/{email}",
                    headers={"hibp-api-key": api_key, "user-agent": "FraudSense-ZM"},
                    timeout=15,
                )
                if resp.status_code == 200:
                    breaches = resp.json()
                    findings.append(LeadFinding(
                        check_type="email_breach", status=FindingStatus.CRITICAL,
                        title=f"Email found in {len(breaches)} data breach(es)",
                        description=f"Email {email} appears in {len(breaches)} known breaches: "
                                    f"{', '.join(b.get('Name', '?') for b in breaches[:5])}.",
                        score_impact=-0.3, source="Have I Been Pwned",
                        source_url=f"https://haveibeenpwned.com/account/{email}",
                        details={"email": email, "breach_count": len(breaches), "breaches": breaches},
                    ))
                elif resp.status_code == 404:
                    findings.append(LeadFinding(
                        check_type="email_breach", status=FindingStatus.CLEAN,
                        title="Email not found in known data breaches",
                        description=f"No breaches found for {email} on Have I Been Pwned.",
                        score_impact=0.1, source="Have I Been Pwned",
                        details={"email": email},
                    ))
            except Exception as e:
                logger.warning("hibp_check_failed", email=email, error=str(e))
                findings.append(LeadFinding(
                    check_type="email_breach", status=FindingStatus.INFO,
                    title=f"HIBP check failed: {str(e)[:60]}",
                    score_impact=0.0, source="Have I Been Pwned",
                ))
        else:
            findings.append(LeadFinding(
                check_type="email_breach", status=FindingStatus.INFO,
                title="HIBP check skipped (no API key)",
                description="Set HIBP_API_KEY for breach database lookups.",
                score_impact=0.0, source="Have I Been Pwned",
            ))
        return findings

    def _check_phone_carrier(self, digits: str) -> List[LeadFinding]:
        findings = []
        carrier = self._detect_carrier(digits)
        if carrier:
            findings.append(LeadFinding(
                check_type="phone_carrier", status=FindingStatus.INFO,
                title=f"Carrier: {carrier}",
                score_impact=0.0, source="Carrier Lookup",
                details={"phone": digits, "carrier": carrier},
            ))
        return findings

    def _detect_carrier(self, digits: str) -> str | None:
        if len(digits) < 9:
            return None
        # Take the 2-digit network code right after any country code (260) /
        # trunk prefix (0), e.g. "260971234567" or "0971234567" -> "97".
        code = digits[-9:-7]
        mtn = {"76", "96"}
        airtel = {"77", "97"}
        zamtel = {"75", "95"}
        if code in mtn:
            return "MTN Zambia"
        if code in airtel:
            return "Airtel Zambia"
        if code in zamtel:
            return "Zamtel"
        return None

    async def _check_phone_scam_db(self, digits: str, db: AsyncSession) -> List[LeadFinding]:
        findings = []
        try:
            q = select(ScamReport).where(
                ScamReport.phone_number.contains(digits[-9:]) if len(digits) >= 9
                else ScamReport.phone_number == digits
            )
            result = await db.execute(q)
            reports = result.scalars().all()
            verified = [r for r in reports if r.status == ReportStatus.VERIFIED]

            if verified:
                findings.append(LeadFinding(
                    check_type="phone_carrier", status=FindingStatus.CRITICAL,
                    title=f"Phone found in {len(verified)} verified scam report(s)",
                    description=f"This phone number appears in {len(verified)} verified scam reports in the FraudSense community database.",
                    score_impact=-0.4, source="FraudSense Community Intel",
                    details={"phone": digits, "report_count": len(verified), "categories": list(set(r.category for r in verified))},
                ))
            elif reports:
                findings.append(LeadFinding(
                    check_type="phone_carrier", status=FindingStatus.WARNING,
                    title=f"Phone found in {len(reports)} scam report(s) (pending verification)",
                    description=f"This number appears in {len(reports)} reports awaiting verification.",
                    score_impact=-0.15, source="FraudSense Community Intel",
                    details={"phone": digits, "report_count": len(reports)},
                ))
            else:
                findings.append(LeadFinding(
                    check_type="phone_carrier", status=FindingStatus.CLEAN,
                    title="Phone not found in scam report database",
                    description="This number has no associated scam reports in our community database.",
                    score_impact=0.05, source="FraudSense Community Intel",
                    details={"phone": digits},
                ))
        except Exception as e:
            logger.warning("scam_db_check_failed", phone=digits, error=str(e))
        return findings

    async def _check_email_scam_db(self, email: str, db: AsyncSession) -> List[LeadFinding]:
        findings = []
        try:
            q = select(ScamReport).where(ScamReport.reporter_email == email)
            result = await db.execute(q)
            reports = result.scalars().all()
            if reports:
                findings.append(LeadFinding(
                    check_type="email_breach", status=FindingStatus.WARNING,
                    title=f"Email used to submit {len(reports)} scam report(s)",
                    description=f"This email address has been used to submit {len(reports)} reports to our platform.",
                    score_impact=-0.1, source="FraudSense Community Intel",
                    details={"email": email, "report_count": len(reports)},
                ))
        except Exception as e:
            logger.warning("email_scam_db_check_failed", email=email, error=str(e))
        return findings

    async def _check_email_from_domain(self, domain: str, db: AsyncSession) -> List[LeadFinding]:
        findings = []
        try:
            q = select(ScamReport).where(ScamReport.reporter_email.like(f"%@{domain}"))
            result = await db.execute(q)
            reports = result.scalars().all()
            if reports:
                findings.append(LeadFinding(
                    check_type="website_reputation", status=FindingStatus.WARNING,
                    title=f"Domain email used in {len(reports)} scam report(s)",
                    description=f"Emails from {domain} were used to submit {len(reports)} reports to FraudSense.",
                    score_impact=-0.1, source="FraudSense Community Intel",
                    details={"domain": domain, "report_count": len(reports)},
                ))
        except Exception as e:
            logger.warning("domain_scam_check_failed", domain=domain, error=str(e))
        return findings

    def _check_person_verification(self, person_name: str) -> List[LeadFinding]:
        raw_parts = person_name.split()
        # Only count parts that look like an actual name token (letters, hyphens,
        # apostrophes) -- rejects digits/symbols someone pastes in to game the
        # "two-part name" heuristic below.
        name_parts = [p for p in raw_parts if len(p) > 1 and re.fullmatch(r"[A-Za-z'\-]+", p)]

        if len(name_parts) < 2:
            return [LeadFinding(
                check_type="person_verification", status=FindingStatus.WARNING,
                title="Borrower name is incomplete",
                description="A single or very short name is weak for lender onboarding. Request full legal name before disbursement.",
                score_impact=-0.12, source="Identity Heuristics",
                details={"person_name": person_name, "name_parts": len(name_parts)},
            )]

        lowered = [p.lower() for p in name_parts]
        if len(set(lowered)) < len(lowered):
            return [LeadFinding(
                check_type="person_verification", status=FindingStatus.WARNING,
                title="Name repeats the same word",
                description=(
                    f"'{person_name}' uses the same word for more than one name part, which is a common "
                    "placeholder/test-data pattern rather than a real legal name."
                ),
                score_impact=-0.15, source="Identity Heuristics",
                details={"person_name": person_name, "name_parts": len(name_parts)},
            )]

        return [LeadFinding(
            check_type="person_verification", status=FindingStatus.CLEAN,
            title="Full name structure looks plausible",
            description=(
                f"'{person_name}' includes at least two distinct name parts. This is a basic FORMAT check only -- "
                "it does not confirm the name is real, spelled correctly, or belongs to this borrower. Strong "
                "verification still requires document, phone-ownership, and registry corroboration."
            ),
            score_impact=0.04, source="Identity Heuristics",
            details={"person_name": person_name, "name_parts": len(name_parts)},
        )]

    async def _check_application_velocity(
        self, phone_digits: str, id_digits: str, email: str, db: AsyncSession,
    ) -> List[LeadFinding]:
        """Cross-application loan-stacking / bot-application detection.

        Uses only data this platform already owns (past LeadInvestigation rows),
        so it works from day one with no external dependency -- unlike the
        scam-report checks, which need accumulated community reports.
        """
        findings: List[LeadFinding] = []
        conditions = []
        if phone_digits:
            conditions.append(LeadInvestigation.subject_phone == phone_digits)
        if id_digits:
            conditions.append(LeadInvestigation.subject_national_id == id_digits)
        if email:
            conditions.append(LeadInvestigation.subject_email == email)
        if not conditions:
            return findings

        try:
            q = select(LeadInvestigation).where(or_(*conditions)).order_by(
                LeadInvestigation.created_at.desc()
            ).limit(50)
            result = await db.execute(q)
            prior = result.scalars().all()
        except Exception as e:
            logger.warning("velocity_check_failed", error=str(e))
            return findings

        if not prior:
            return findings

        window_start = datetime.utcnow() - timedelta(hours=24)
        recent = [p for p in prior if p.created_at and p.created_at >= window_start]
        prior_high_risk = [p for p in prior if p.verdict in ("LIKELY_FRAUD", "CONFIRMED_SCAM")]

        if len(recent) >= 2:
            findings.append(LeadFinding(
                check_type="application_velocity", status=FindingStatus.CRITICAL,
                title=f"Same phone/ID/email used in {len(recent) + 1} applications in the last 24 hours",
                description="This phone number, national ID, or email was submitted for borrower verification "
                            f"{len(recent)} other time(s) in the last 24 hours. This matches loan-stacking or "
                            "bot-application behavior and should not be auto-approved.",
                score_impact=-0.45, source="Application Velocity",
                details={"recent_count": len(recent), "window_hours": 24},
            ))
        elif len(recent) == 1:
            findings.append(LeadFinding(
                check_type="application_velocity", status=FindingStatus.WARNING,
                title="Same phone/ID/email seen in another recent application",
                description="This borrower's phone number, national ID, or email matches another verification "
                            "request in the last 24 hours. Confirm this is not a duplicate or stacked application.",
                score_impact=-0.15, source="Application Velocity",
                details={"recent_count": len(recent), "window_hours": 24},
            ))

        if prior_high_risk:
            findings.append(LeadFinding(
                check_type="application_velocity", status=FindingStatus.CRITICAL,
                title=f"Same identity previously scored high risk ({len(prior_high_risk)}x)",
                description="A prior verification using this phone number, national ID, or email was scored "
                            "LIKELY_FRAUD or CONFIRMED_SCAM.",
                score_impact=-0.5, source="Application Velocity",
                details={"prior_flagged_count": len(prior_high_risk)},
            ))

        return findings

    def _update_investigation(self, investigation: LeadInvestigation, findings: List[LeadFinding]):
        evidence_balance = 0.0
        critical = warning = info = clean = 0
        for f in findings:
            evidence_balance += f.score_impact
            if f.status == FindingStatus.CRITICAL:
                critical += 1
            elif f.status == FindingStatus.WARNING:
                warning += 1
            elif f.status == FindingStatus.INFO:
                info += 1
            elif f.status == FindingStatus.CLEAN:
                clean += 1

        risk = max(0.0, min(1.0, 0.5 - evidence_balance))
        if critical:
            risk = max(risk, min(1.0, 0.72 + (critical * 0.08)))
        elif warning:
            risk = max(risk, min(0.84, 0.48 + (warning * 0.08)))

        investigation.overall_score = round(risk * 100, 1)
        investigation.finding_count = len(findings)
        investigation.critical_count = critical
        investigation.warning_count = warning
        investigation.info_count = info
        investigation.clean_count = clean

        if risk >= 0.85:
            investigation.risk_level = RiskLevel.CONFIRMED_SCAM
            investigation.verdict = "CONFIRMED_SCAM"
        elif risk >= 0.65:
            investigation.risk_level = RiskLevel.LIKELY_FRAUD
            investigation.verdict = "LIKELY_FRAUD"
        elif risk >= 0.40:
            investigation.risk_level = RiskLevel.SUSPICIOUS
            investigation.verdict = "SUSPICIOUS"
        else:
            investigation.risk_level = RiskLevel.SAFE
            investigation.verdict = "SAFE"

        critical_reasons = [f.title for f in findings if f.status == FindingStatus.CRITICAL]
        warning_reasons = [f.title for f in findings if f.status == FindingStatus.WARNING]
        parts = []
        if critical_reasons:
            parts.append(f"CRITICAL: {'; '.join(critical_reasons[:3])}")
        if warning_reasons:
            parts.append(f"WARNINGS: {'; '.join(warning_reasons[:3])}")
        investigation.summary = " | ".join(parts) if parts else "No significant red flags detected."

    # Standard Zambian NRC pattern: 6 digits / 2 digits (district+year) / 1 check digit,
    # e.g. "123456/78/9". Accepts "/", "-", or space as the separator, or no separator.
    NRC_PATTERN = re.compile(r"^(\d{6})[\/\-\s]?(\d{2})[\/\-\s]?(\d)$")

    def _check_national_id_presence(self, national_id: str) -> List[LeadFinding]:
        if not national_id:
            return [LeadFinding(
                check_type="identity_document", status=FindingStatus.WARNING,
                title="National ID not provided",
                description="Lenders should not disburse without a valid NRC/national ID or equivalent KYC document.",
                score_impact=-0.18, source="KYC Completeness",
                details={"national_id_present": False},
            )]
        cleaned = national_id.strip()
        digits = re.sub(r"\D", "", cleaned)

        if self.NRC_PATTERN.match(cleaned):
            return [LeadFinding(
                check_type="identity_document", status=FindingStatus.CLEAN,
                title="National ID matches standard NRC format",
                description="The provided ID matches the standard Zambian NRC pattern (######/##/#). This "
                            "confirms FORMAT only -- it does not confirm the ID exists or belongs to this "
                            "borrower. No NRC registry API is integrated yet.",
                score_impact=0.10, source="KYC Completeness",
                details={"national_id_present": True, "format_valid": True, "digit_count": len(digits)},
            )]
        if len(digits) < 6:
            return [LeadFinding(
                check_type="identity_document", status=FindingStatus.WARNING,
                title="National ID format looks weak",
                description="The provided ID is too short to be a strong identity signal. Verify manually before disbursement.",
                score_impact=-0.16, source="KYC Completeness",
                details={"national_id_present": True, "format_valid": False, "digit_count": len(digits)},
            )]
        return [LeadFinding(
            check_type="identity_document", status=FindingStatus.WARNING,
            title="National ID does not match standard NRC format",
            description="Expected the Zambian NRC pattern ######/##/# (e.g. 123456/78/9). What was entered "
                        "doesn't match that structure -- verify the physical document before disbursement.",
            score_impact=-0.08, source="KYC Completeness",
            details={"national_id_present": True, "format_valid": False, "digit_count": len(digits)},
        )]

    def _check_affordability(self, requested_amount: float | None, monthly_income: float | None) -> List[LeadFinding]:
        if requested_amount is None or monthly_income is None or monthly_income <= 0:
            return [LeadFinding(
                check_type="loan_affordability", status=FindingStatus.INFO,
                title="Affordability not fully assessed",
                description="Provide requested amount and monthly income to add a basic lender risk signal.",
                score_impact=0.0, source="Loan Policy",
                details={"requested_amount": requested_amount, "monthly_income": monthly_income},
            )]
        ratio = requested_amount / monthly_income
        if ratio > 3:
            return [LeadFinding(
                check_type="loan_affordability", status=FindingStatus.WARNING,
                title=f"Requested amount is {ratio:.1f}x monthly income",
                description="The request is high relative to stated income. Require manual affordability checks before approval.",
                score_impact=-0.14, source="Loan Policy",
                details={"requested_amount": requested_amount, "monthly_income": monthly_income, "ratio": ratio},
            )]
        return [LeadFinding(
            check_type="loan_affordability", status=FindingStatus.CLEAN,
            title=f"Requested amount is {ratio:.1f}x monthly income",
            description="The requested amount is within the basic demo affordability threshold.",
            score_impact=0.08, source="Loan Policy",
            details={"requested_amount": requested_amount, "monthly_income": monthly_income, "ratio": ratio},
        )]

    async def _check_phone_otp(self, id_token: str, claimed_phone: str) -> Tuple[LeadFinding, bool]:
        """Verify phone ownership via Firebase OTP, if configured.

        Returns (finding, phone_verified). Never raises -- a misconfigured or
        disabled deployment degrades to an informational finding, not a hard
        failure of the whole borrower-verification call.
        """
        result = await phone_verification_service.verify_phone_ownership(id_token, claimed_phone)

        if not result.ok:
            return LeadFinding(
                check_type="phone_ownership", status=FindingStatus.INFO,
                title="Phone OTP verification not available",
                description=result.reason,
                score_impact=0.0, source="Firebase Phone Auth",
                details={"enabled": phone_verification_service.is_enabled()},
            ), False

        if not result.verified:
            return LeadFinding(
                check_type="phone_ownership", status=FindingStatus.WARNING,
                title="Phone OTP token could not be verified",
                description=result.reason,
                score_impact=-0.10, source="Firebase Phone Auth",
                details={},
            ), False

        if not result.matches_claimed_phone:
            return LeadFinding(
                check_type="phone_ownership", status=FindingStatus.CRITICAL,
                title="Verified phone does not match submitted phone number",
                description="The OTP was verified for a different phone number than the one submitted on this "
                            "application. This is a strong spoofing/fraud signal -- do not proceed without "
                            "manual review.",
                score_impact=-0.5, source="Firebase Phone Auth",
                details={"token_phone_digits": result.token_phone_digits},
            ), False

        return LeadFinding(
            check_type="phone_ownership", status=FindingStatus.CLEAN,
            title="Phone ownership verified via OTP",
            description="The applicant proved control of this phone number via a one-time SMS code. This "
                        "confirms phone ownership only -- it does not confirm mobile-money wallet name-match.",
            score_impact=0.30, source="Firebase Phone Auth",
            details={"firebase_uid": result.firebase_uid},
        ), True

    def _safe_float(self, value: Any) -> float | None:
        try:
            if value in (None, ""):
                return None
            return float(value)
        except (TypeError, ValueError):
            return None

    def _identity_confidence(
        self,
        findings: List[LeadFinding],
        has_name: bool,
        has_phone: bool,
        has_id: bool,
        phone_verified: bool = False,
    ) -> int:
        # Presence of a field only proves the form was filled in, not that the
        # data is real -- so presence contributes a modest baseline. Reaching
        # approval-grade confidence requires actual CLEAN checks (scam-db,
        # NRC format, velocity, etc.) or real verification (phone OTP), not
        # just non-empty fields.
        confidence = 15
        confidence += 6 if has_name else 0
        confidence += 8 if has_phone else 0
        confidence += 8 if has_id else 0
        confidence += 20 if phone_verified else 0
        confidence += sum(9 for f in findings if f.status == FindingStatus.CLEAN)
        confidence -= sum(14 for f in findings if f.status == FindingStatus.WARNING)
        confidence -= sum(30 for f in findings if f.status == FindingStatus.CRITICAL)
        return max(0, min(100, confidence))

    def _borrower_decision(
        self,
        risk_score: float,
        identity_confidence: int,
        findings: List[LeadFinding],
        has_phone: bool,
        has_id: bool,
    ) -> str:
        has_critical = any(f.status == FindingStatus.CRITICAL for f in findings)
        if has_critical or risk_score >= 75 or identity_confidence < 35:
            return "decline"
        # Never straight-through approve a borrower we ran zero identity checks
        # against (e.g. only a name was submitted) -- there's nothing to verify.
        if not (has_phone or has_id):
            return "manual_review"
        if risk_score >= 45 or identity_confidence < 65:
            return "manual_review"
        return "approve"

    def _decision_reasons(
        self,
        findings: List[LeadFinding],
        identity_confidence: int,
        requested_amount: float | None,
        monthly_income: float | None,
    ) -> List[str]:
        reasons = [f.title for f in findings if f.status in (FindingStatus.CRITICAL, FindingStatus.WARNING)]
        if identity_confidence < 65:
            reasons.append(f"Identity confidence is {identity_confidence}%, below straight-through approval threshold")
        if requested_amount is None or monthly_income is None:
            reasons.append("Affordability inputs are incomplete")
        return reasons[:8] or ["No major fraud indicators found in available OSINT/community checks"]

    def _recommended_controls(self, decision: str, findings: List[LeadFinding]) -> List[str]:
        if decision == "decline":
            return [
                "Do not disburse automatically",
                "Require in-person KYC or verified document check",
                "Escalate to fraud review if phone/domain appears in scam intelligence",
            ]
        if decision == "manual_review":
            return [
                "Hold disbursement pending analyst review",
                "Request national ID, proof of income, and phone ownership evidence",
                "Call back using a verified number before approving",
            ]
        return [
            "Proceed if standard credit policy passes",
            "Keep monitoring repayment/contact changes",
            "Re-run verification before repeat or higher-value loans",
        ]

    def _finding_to_dict(self, f: LeadFinding) -> Dict[str, Any]:
        return {
            "check_type": f.check_type,
            "status": f.status.value if hasattr(f.status, "value") else f.status,
            "title": f.title,
            "description": f.description,
            "score_impact": f.score_impact,
            "source": f.source,
            "source_url": f.source_url,
            "details": f.details or {},
            "occurred_at": f.occurred_at.isoformat() if f.occurred_at else None,
        }


lead_intelligence_service = LeadIntelligenceService()
