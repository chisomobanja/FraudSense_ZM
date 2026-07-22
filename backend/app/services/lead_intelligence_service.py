import ssl
import socket
import structlog
import re
from datetime import datetime, timezone, timedelta
from typing import List, Tuple, Optional
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead_intelligence import (
    LeadInvestigation, LeadFinding, InputType, RiskLevel, FindingStatus,
)
from app.models.community import ScamReport, ReportStatus
from app.config import settings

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
        if len(digits) >= 3:
            prefix = digits[-9:-6] if len(digits) >= 9 else digits[:3]
            mtn = {"97", "95", "96", "99"}
            airtel = {"98", "94", "93", "92"}
            zamtel = {"96", "90", "91"}
            if prefix[:2] in mtn:
                return "MTN Zambia"
            elif prefix[:2] in airtel:
                return "Airtel Zambia"
            elif prefix[:2] in zamtel:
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
        return [LeadFinding(
            check_type="person_verification", status=FindingStatus.INFO,
            title="Person verification (LinkedIn stub)",
            description=f"Full person verification for '{person_name}' requires LinkedIn API access and "
                        f"fraudster database integration. Currently available as manual investigation step.",
            score_impact=0.0, source="Person Verification",
            details={"person_name": person_name},
        )]

    def _update_investigation(self, investigation: LeadInvestigation, findings: List[LeadFinding]):
        total_impact = 0.5
        critical = warning = info = clean = 0
        for f in findings:
            total_impact += f.score_impact
            if f.status == FindingStatus.CRITICAL:
                critical += 1
            elif f.status == FindingStatus.WARNING:
                warning += 1
            elif f.status == FindingStatus.INFO:
                info += 1
            elif f.status == FindingStatus.CLEAN:
                clean += 1

        score = max(0.0, min(1.0, total_impact))
        investigation.overall_score = round(score * 100, 1)
        investigation.finding_count = len(findings)
        investigation.critical_count = critical
        investigation.warning_count = warning
        investigation.info_count = info
        investigation.clean_count = clean

        if score >= 0.85:
            investigation.risk_level = RiskLevel.CONFIRMED_SCAM
            investigation.verdict = "CONFIRMED_SCAM"
        elif score >= 0.65:
            investigation.risk_level = RiskLevel.LIKELY_FRAUD
            investigation.verdict = "LIKELY_FRAUD"
        elif score >= 0.40:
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


lead_intelligence_service = LeadIntelligenceService()
