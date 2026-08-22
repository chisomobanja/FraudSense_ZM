"""
Bootstrap demo data for FraudSense ZM.
Creates realistic Zambian mobile money fraud demonstration data.
Idempotent — safe to call on every startup (checks for existing data).
"""
import random
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import select, func

from app.database import AsyncSessionLocal
from app.models.transaction import Transaction, TransactionStatus, RiskLevel
from app.models.alert import Alert, AlertStatus, AlertType
from app.models.case import Case, CaseStatus, CasePriority, CaseNote
from app.models.community import ScamReport, ReportCategory, ReportStatus
from app.models.entity import Entity, EntityType, EntityRelationship
from app.models.user import User, UserRole
from app.models.technique import FraudTactic, FraudTechnique, FraudTechniqueDetection, TechniqueStatus
from app.core.security import hash_password

random.seed(42)

CITIES = ["Lusaka", "Kitwe", "Ndola", "Livingstone", "Kabwe", "Chipata", "Mufulira", "Chingola", "Solwezi", "Kasama"]
PROVIDERS = ["mtn", "airtel", "zamtel"]
MERCHANT_CATS = ["mobile_money_transfer", "airtime_purchase", "utility_payment", "retail_pos", "atm_withdrawal", "online_payment", "betting_gambling", "loan_repayment", "salary_payment"]
CATEGORIES = list(ReportCategory)

FIRST_NAMES = ["James", "Mary", "Peter", "Grace", "John", "Alice", "David", "Esther", "Joseph", "Ruth", "Samuel", "Joyce", "Daniel", "Sarah", "Paul", "Agnes", "Patrick", "Dorothy", "Charles", "Margaret", "Michael", "Elizabeth", "Thomas", "Catherine", "Christopher", "Florence", "Andrew", "Martha", "Brian", "Victoria"]
LAST_NAMES = ["Banda", "Mwale", "Phiri", "Tembo", "Zulu", "Mulenga", "Mwanza", "Chanda", "Ngoma", "Kasonde", "Chisenga", "Mumba", "Simwaka", "Kunda", "Mkandawire", "Sakala", "Musonda", "Bwalya", "Simpemba", "Kabwe"]
DESCRIPTIONS = [
    "Received a call claiming to be from the bank asking for OTP. Sent money to a 'security account'.",
    "Was promised a quick loan with low interest after paying a K150 registration fee. Never received the loan.",
    "Someone impersonated my relative on WhatsApp asking for emergency money for hospital bills.",
    "Fake investment scheme promising 20% monthly returns. Collected money from multiple people then disappeared.",
    "Received SMS about winning a prize. Had to pay 'processing fee' to claim it.",
    "Person claimed to be an MTN agent offering discounted airtime bundles. Took payment and vanished.",
    "Fake employer offering remote job. Required 'work permit processing fee' of K2,500.",
    "Someone called pretending to be from ZRA saying I owed back taxes and would be arrested unless I paid immediately.",
    "Fraudster posed as a car buyer on Facebook Marketplace, sent fake payment confirmation and asked for 'refund of overpayment'.",
    "Received phishing SMS with link claiming my mobile money account was compromised. Almost entered my PIN.",
    "Someone called claiming to be from Airtel customer care and asked me to dial *121* followed by a code to 'secure my account'.",
    "Investment group on WhatsApp promising daily returns on mobile money. Multiple members lost money.",
    "Fake landlord on Property24 asking for deposit before showing the house. Never existed.",
    "Received call from 'police officer' saying my son was arrested and needed bail money immediately.",
    "Someone hacked my friend's Facebook and asked everyone for emergency funds. Several people sent money.",
]

def _rng():
    return random.Random()

rng = random.Random(42)

def pick(items):
    return items[rng.randint(0, len(items) - 1)]

def backdate(days_ago=0, hours_ago=0):
    return datetime.utcnow() - timedelta(days=days_ago, hours=hours_ago)

def gen_phone(prefix="97"):
    return f"+260{prefix}{rng.randint(100000, 999999):06d}"

def gen_amount(scale="medium"):
    if scale == "micro":
        return round(rng.uniform(1, 4.99), 2)
    elif scale == "small":
        return round(rng.uniform(5, 500), 2)
    elif scale == "medium":
        return round(rng.uniform(500, 10000), 2)
    elif scale == "large":
        return round(rng.uniform(10001, 50000), 2)
    elif scale == "very_large":
        return round(rng.uniform(50001, 150000), 2)
    return round(rng.uniform(100, 5000), 2)

# ── Scammer profiles ──────────────────────────────────────────────────────────
def _build_scammers() -> List[Dict[str, Any]]:
    scammers = []
    for i in range(120):
        name = f"{pick(FIRST_NAMES)} {pick(LAST_NAMES)}"
        provider = pick(PROVIDERS)
        prefix_map = {"mtn": "96", "airtel": "97", "zamtel": "95"}
        prefix = prefix_map[provider]
        phone = gen_phone(prefix)
        category = pick(CATEGORIES)
        city = pick(CITIES)
        scammers.append({"phone": phone, "name": name, "category": category, "city": city, "provider": provider})
    return scammers

def _build_clean_accounts() -> List[Dict[str, Any]]:
    accounts = []
    for i in range(50):
        name = f"{pick(FIRST_NAMES)} {pick(LAST_NAMES)}"
        provider = pick(PROVIDERS)
        prefix_map = {"mtn": "96", "airtel": "97", "zamtel": "95"}
        prefix = prefix_map[provider]
        phone = gen_phone(prefix)
        city = pick(CITIES)
        accounts.append({"phone": phone, "name": name, "city": city, "provider": provider})
    return accounts

SCAMMER_PROFILES = _build_scammers()
CLEAN_ACCOUNTS = _build_clean_accounts()

# ── Categories that match each scam category with realistic descriptions ───────
def _desc_for_category(cat: ReportCategory) -> str:
    idx = rng.randint(0, len(DESCRIPTIONS) - 1)
    return DESCRIPTIONS[idx]

async def seed_all():
    async with AsyncSessionLocal() as db:
        existing_tx = await db.scalar(select(func.count(Transaction.id)))
        if existing_tx and existing_tx > 50:
            return

        # ── Default admin user ────────────────────────────────────────────────
        existing_user = await db.scalar(select(User).where(User.email == "admin@fraudsense.com"))
        if not existing_user:
            admin_user = User(
                id=str(uuid.uuid4()),
                email="admin@fraudsense.com",
                hashed_password=hash_password("admin123"),
                full_name="Admin User",
                role=UserRole.SUPER_ADMIN,
                is_active=True,
            )
            db.add(admin_user)
            analyst_user = User(
                id=str(uuid.uuid4()),
                email="analyst@fraudsense.com",
                hashed_password=hash_password("analyst123"),
                full_name="Alice Kamanga",
                role=UserRole.ANALYST,
                is_active=True,
            )
            db.add(analyst_user)
            await db.flush()

        # ── Fraud tactics & techniques ─────────────────────────────────────────
        existing_tactics = await db.scalar(select(func.count(FraudTactic.id)))
        if not existing_tactics or existing_tactics == 0:
            tactics_data = [
                ("FZ-TA001", "Identity & Account Manipulation", "Techniques that exploit or fabricate identity to gain unauthorised access", 1),
                ("FZ-TA002", "Transaction Abuse", "Direct manipulation of transaction processes for illicit gain", 2),
                ("FZ-TA003", "Obfuscation", "Techniques used to hide, anonymise, or misdirect detection efforts", 3),
                ("FZ-TA004", "Collusion & Networks", "Coordinated fraud involving multiple actors or compromised entities", 4),
                ("FZ-TA005", "Social Engineering", "Psychological manipulation to trick victims into revealing information or sending money", 5),
                ("FZ-TA006", "Platform Abuse", "Exploitation of mobile money platform features, integrations, or partner channels", 6),
            ]
            tactic_map = {}
            for tid, tname, tdesc, torder in tactics_data:
                tactic = FraudTactic(
                    id=str(uuid.uuid4()), tactic_id=tid, name=tname, description=tdesc, order=torder
                )
                db.add(tactic)
                tactic_map[tid] = tactic
            await db.flush()

            techniques_data = [
                ("FZ-T001", "FZ-TA001", "Account Takeover (ATO)", TechniqueStatus.ACTIVE, "Fraudster gains unauthorised access to a victim's mobile money account through credential theft, SIM swap, or phishing. Once inside, they transfer funds, change PINs, and lock out the legitimate user.", ["machine_learning", "behavioural_analytics", "entity_resolution"], ["Multiple failed logins", "Password reset requests", "Unknown device login", "PIN change followed by transfer", "Login from unusual location"], ["Enforce MFA", "Device fingerprinting", "Behavioural biometrics", "SMS login alerts", "Cooldown on PIN changes"], ["Transaction logs", "Login audit trail", "Device intelligence", "SIM registration data"]),
                ("FZ-T002", "FZ-TA001", "Synthetic Identity Fraud", TechniqueStatus.ACTIVE, "Creation of fake identities using a combination of real and fabricated information to open mobile money accounts. These synthetic identities are built over time to establish trust before committing fraud.", ["machine_learning", "entity_resolution", "graph_analysis"], ["Account created with minimal KYC", "Gradual activity building over weeks", "Multiple accounts sharing same device", "Inconsistencies in identity data", "No credit history or bureau match"], ["Strengthen KYC verification", "Cross-reference national ID database", "Device fingerprinting at registration", "Link analysis for shared attributes", "Minimum account age for high-value tx"], ["KYC records", "Device registry", "Identity verification APIs", "National population register"]),
                ("FZ-T003", "FZ-TA001", "Device Spoofing / Emulator Fraud", TechniqueStatus.ACTIVE, "Use of emulators, rooted devices, or MAC address spoofing to register multiple accounts or bypass device-based fraud detection. Common in SIM box fraud and mass registration campaigns.", ["device_intelligence", "entity_resolution"], ["Emulator or rooted device detected", "Multiple accounts from same device ID", "GPS location inconsistent with IP", "MAC address rotation pattern", "Abnormal sensor readings"], ["Device integrity checks at login", "App attestation (Play Integrity)", "GPS vs IP geolocation cross-check", "Limit accounts per device", "Detect VM/emulator environments"], ["Device fingerprint SDK", "GPS coordinates", "IP geolocation", "App integrity reports"]),
                ("FZ-T004", "FZ-TA001", "SIM Swap Exploitation", TechniqueStatus.ACTIVE, "Fraudster convinces mobile network operator to transfer victim's number to a new SIM card controlled by the attacker. Once active, SMS-based OTPs and login alerts go to the attacker's device.", ["sim_swap_detector", "behavioural_analytics"], ["Sudden loss of network service", "SMS not received for OTPs", "Account activity from new device", "SIM change followed by high-value tx", "Porting request outside business hours"], ["Register SIM swap alerts", "Cooldown period after SIM change", "Require in-person SIM swap", "Block high-value tx for 24h post-swap", "Notify user of SIM change via email"], ["Transaction history", "Device fingerprint", "IP address", "Mobile network operator APIs", "SIM registration database", "Network signalling data"]),
                ("FZ-T005", "FZ-TA001", "New Account Fraud", TechniqueStatus.ACTIVE, "Fraudster opens a mobile money account with the specific intent of using it for fraudulent activity immediately or after a short seasoning period. Often associated with stolen or fabricated IDs.", ["machine_learning", "behavioural_analytics", "graph_analysis"], ["First transaction is high-value", "Account funded from flagged source", "Multiple new accounts sending to same recipient", "KYC documents appear scanned/photocopied", "Account opened just before fraud spike"], ["Mandatory waiting period", "Progressive transaction limits for new accounts", "Cross-reference with fraud databases", "Verify KYC documents via OCR", "Require initial small transactions"], ["KYC verification logs", "Account opening timestamps", "ID verification results", "Bureau checks"]),
                ("FZ-T010", "FZ-TA002", "Velocity / Rapid Transaction Fraud", TechniqueStatus.ACTIVE, "Unusually high number of transactions in a short time window, designed to exceed detection thresholds or exhaust balances before monitoring systems flag the activity.", ["velocity_engine", "machine_learning"], ["Multiple tx in under 5 minutes", "Declining tx amounts (testing limits)", "Transactions to multiple recipients", "Rapid cash-out after deposit", "Same amount repeated rapidly"], ["Per-account velocity limits", "Per-device velocity limits", "Time-based transaction throttling", "Alert on threshold breach", "Dynamic limit adjustment"], ["Transaction timestamps", "In-memory counters (Redis)", "Account activity logs", "Session data"]),
                ("FZ-T011", "FZ-TA002", "Structuring / Smurfing", TechniqueStatus.ACTIVE, "Breaking large amounts into smaller transactions to avoid detection thresholds, reporting limits, or triggering AML alerts. Multiple accounts may be used in coordination.", ["machine_learning", "graph_analysis"], ["Transactions just below reporting threshold", "Sequential tx from same account", "Multiple accounts depositing to same recipient", "Round amounts split unevenly", "Tx pattern matches structural breakpoints"], ["Monitor transactions near thresholds", "Link analysis for common recipients", "Alert on repeated sub-threshold tx", "Aggregate tx within time windows", "Correlate across accounts"], ["Transaction records", "AML reporting system", "Entity link analysis"]),
                ("FZ-T012", "FZ-TA002", "Round Amount Laundering", TechniqueStatus.ACTIVE, "Use of round amounts (e.g. K1,000, K5,000, K10,000) to layer illicit funds. Round numbers are statistically less common in legitimate person-to-person transfers but common in fraud proceeds.", ["machine_learning"], ["Amount is exact multiple of 100", "Receiver account shows only round tx", "Round tx followed by cash-out", "No cents in amount field", "Amount matches common thresholds"], ["Flag round amounts above threshold", "Analyse receiver tx history", "Correlate with cash-out patterns", "Require additional verification for round tx over K5,000"], ["Transaction amounts", "Receiver account history", "Cash-out records"]),
                ("FZ-T013", "FZ-TA002", "Micro-Transaction Probing", TechniqueStatus.ACTIVE, "Small transactions (<K5) used to test account validity, verify card details, or probe system defenses before larger fraudulent activity is attempted.", ["machine_learning", "behavioural_analytics"], ["Tx amounts under K5", "Multiple micro-tx to different recipients", "Micro-tx followed by large tx", "Recipient account newly created", "Timestamps in off-hours"], ["Alert on micro-tx clusters", "Block recipient after multiple micro-tx", "Temporary hold on accounts receiving micro-tx", "Combine with reverse-phone lookup"], ["Transaction logs", "Account creation audit"]),
                ("FZ-T014", "FZ-TA002", "Large Value Extraction", TechniqueStatus.ACTIVE, "Single or rapid high-value transactions exceeding K50,000 designed to drain accounts before detection. Often occurs immediately after account takeover.", ["machine_learning", "alert_service", "behavioural_analytics"], ["Tx amount exceeds K50,000", "Sender has no history of large tx", "Tx initiated from new device", "Account balance near-zero after tx", "Recipient is newly created account"], ["Hard limit on daily transaction value", "Step-up authentication for large tx", "Delay high-value tx for manual review", "Notify account holder immediately", "Recipient verification for large tx"], ["Transaction logs", "Account balance history", "ATM/Cash-out records"]),
                ("FZ-T020", "FZ-TA003", "VPN / Proxy / TOR Anonymisation", TechniqueStatus.ACTIVE, "Use of VPNs, proxy servers, or TOR network to mask the true IP address and geographic location of the fraudster, bypassing IP-based geolocation and blacklisting.", ["machine_learning", "ip_intelligence"], ["VPN or proxy detected via IP lookup", "TOR exit node detected", "Rapid IP geolocation changes", "IP inconsistent with device GPS", "ASN belongs to hosting provider not ISP"], ["Check IP against VPN/proxy databases", "Cross-check IP geolocation with GPS", "Flag hosting provider IPs", "Require GPS for high-risk actions", "Block known TOR exit nodes"], ["IP geolocation services", "VPN/proxy detection API", "Device GPS data"]),
                ("FZ-T021", "FZ-TA003", "Off-Hours Operation", TechniqueStatus.ACTIVE, "Conducting fraudulent transactions during off-peak hours (11 PM – 5 AM) when monitoring staffing is reduced, fraud detection response is slower, and the legitimate account holder is likely asleep.", ["machine_learning", "behavioural_analytics"], ["All activity between 11 PM – 5 AM", "Activity at consistent off-hours", "No prior history of night activity", "Tx followed by immediate cash-out at 6 AM", "Pattern of 2 AM bursts"], ["Flag off-hours activity for review", "Higher scrutiny for night transactions", "Delay execution for daylight verification", "Alert account holder for nocturnal tx"], ["Transaction timestamps", "User activity patterns"]),
                ("FZ-T022", "FZ-TA003", "Geographic Anomaly / Location Spoofing", TechniqueStatus.ACTIVE, "Performing transactions from geographic locations inconsistent with the account holder's known residence or travel patterns. May involve GPS spoofing or using proxies to fake location.", ["alert_service", "behavioural_analytics", "machine_learning"], ["GPS inconsistent with billing address", "IP geolocation in different city", "Device location services turned off", "Rapid movement between distant cities", "Transaction from high-risk jurisdiction"], ["GPS vs IP geolocation cross-check", "Check movement feasibility (Haversine)", "Flag transactions from high-risk areas", "Require location for all transactions", "Build user location baseline"], ["GPS coordinates per transaction", "IP geolocation", "User address on file"]),
                ("FZ-T023", "FZ-TA003", "Account Hopping (Same Prefix)", TechniqueStatus.ACTIVE, "Switching between multiple accounts on the same telecom provider (same number prefix) to avoid per-account velocity limits and detection. Exploits the fact that detection often operates per-account.", ["machine_learning"], ["Sender and receiver share mobile prefix", "Fraudster controls both accounts", "Behavioural shift in account usage", "Funds ultimately consolidated to single account", "Multiple accounts share same device ID"], ["Link analysis across accounts", "Device clustering", "Monitor same-prefix fund flows", "Alert on account that receives then immediately sends"], ["Account relationships", "Device registry", "Transaction links"]),
                ("FZ-T024", "FZ-TA003", "Impossible Travel", TechniqueStatus.ACTIVE, "A transaction occurs from a location that could not have been reached from the previous transaction location given the time elapsed. Detected via Haversine distance calculation.", ["impossible_travel_detector", "machine_learning"], ["Consecutive tx in cities >500km apart within 1 hour", "Speed of travel >900 km/h", "GPS and IP geolocation mismatch", "Lack of travel history pattern", "Rapid cross-border tx"], ["Calculate Haversine velocity between tx", "Flag speed > commercial aviation", "Cross-check IP and GPS location", "Alert on impossible travel detection", "Manual review of flagged tx"], ["Transaction geolocation", "IP geolocation history", "Flight/travel records (if available)"]),
                ("FZ-T030", "FZ-TA004", "Fraud Ring Detection", TechniqueStatus.ACTIVE, "Identification of coordinated groups of accounts working together to defraud victims or launder money. Uses graph analysis to detect dense sub-communities with high interconnectivity.", ["graph_analyzer", "advanced_graph_analyzer"], ["Dense subgraph of accounts", "High reciprocity of transactions", "Circular transaction patterns", "Shared device fingerprints", "Same registration IP range"], ["Run community detection (Louvain/Leiden)", "Identify central nodes", "Flag entire sub-community", "Monitor inter-community transactions", "Correlate with external fraud databases"], ["Transaction graph", "Account relationships", "Device graph", "IP graph"]),
                ("FZ-T031", "FZ-TA004", "Money Mule Network", TechniqueStatus.ACTIVE, "Network of accounts that receive fraudulent funds and forward them to central accounts or cash-out points. Mules may be complicit or unwitting victims of romance scams or fake job offers.", ["graph_analyzer", "cash_out_detector"], ["Account receives then immediately sends", "High throughput but low balance", "Transactions to same ultimate recipient", "New account receiving large sums", "Pattern: deposit → forward → cash-out"], ["Flag accounts with high turnover", "Trace funds to ultimate recipient", "Identify layering patterns", "Cross-reference with community reports", "Alert on mule-like behaviour"], ["Transaction graph", "Account velocity metrics", "Cash-out records"]),
                ("FZ-T032", "FZ-TA004", "Fan-Out Collection (Ponzi/Deposit)", TechniqueStatus.ACTIVE, "Multiple accounts sending funds to a single recipient account in a star pattern, characteristic of investment scams, Ponzi schemes, and deposit collection networks.", ["graph_analyzer"], ["Single account receiving from 10+ senders", "Incoming tx amounts are consistent (fixed investment)", "Little to no outgoing tx from collector", "Senders share similar demographics", "Collector account has high in-degree centrality"], ["Monitor high in-degree accounts", "Flag accounts with >5 incoming tx in 24h", "Investigate collector accounts", "Freeze collector account on suspicion", "Cross-reference with scam reports"], ["Transaction graph", "In-degree analysis"]),
                ("FZ-T033", "FZ-TA004", "Layered Transaction Network", TechniqueStatus.ACTIVE, "Complex chain of transactions through multiple accounts designed to obscure the trail from source to destination. Each layer adds distance between the fraud origin and the cash-out point.", ["case_analysis", "graph_analyzer"], ["Transaction chain of 3+ hops", "Each hop changes provider", "Hops occur within short time window", "Final hop is cash-out", "Intermediate accounts have short lifespan"], ["Visualise transaction chains", "Flag chains of length >3", "Alert on rapid multi-hop tx", "Trace funds to exit point", "Build entity resolution across hops"], ["Transaction graph", "Entity resolution", "Temporal analysis"]),
                ("FZ-T034", "FZ-TA004", "Flagged Neighbour Proximity", TechniqueStatus.ACTIVE, "An account that transacts primarily with other flagged or high-risk accounts, increasing its own risk score through association. Detection via neighbour-weighted risk propagation in the entity graph.", ["graph_analyzer"], ["Account has >3 flagged neighbours", "Majority of tx volume is with flagged accounts", "Account created solely to interact with flagged entity", "Risk score rises due to neighbour influence", "Isolated from clean network"], ["Propagate risk scores through graph", "Flag accounts with high flagged neighbour ratio", "Community-level risk scoring", "Network quarantine of heavily flagged groups"], ["Entity graph", "Risk score propagation model"]),
                ("FZ-T035", "FZ-TA004", "Merchant Collusion", TechniqueStatus.ACTIVE, "Merchant accounts complicit in fraud — either knowingly processing fraudulent transactions or being operated by fraudsters to cash out illicit funds. Often detected through entity link analysis and abnormal transaction volumes.", ["merchant_collusion_detector", "entity_resolution"], ["Merchant linked to multiple flagged accounts", "Abnormal transaction volume for merchant type", "Merchant registered recently with minimal KYC", "Disproportionate number of high-value tx", "Merchant shares device/address with flagged entity"], ["Entity link analysis for merchant-flagged connections", "Volume anomaly detection per merchant", "Strengthen merchant onboarding KYC", "Periodic merchant review", "Terminate colluding merchants"], ["Merchant registration data", "Transaction records per merchant", "Entity relationships"]),
                ("FZ-T040", "FZ-TA005", "Impersonation Scam (Phone Call)", TechniqueStatus.ACTIVE, "Fraudster calls victim pretending to be a bank official, mobile network operator, police officer, or family member in distress. Uses social pressure to convince victim to send money or disclose PIN.", ["community_intel", "osint"], ["Victim reports unsolicited call", "Caller ID spoofed", "Fraudster knows personal details", "Urgent demand for money", "Follow-up calls from different numbers"], ["Public awareness campaigns", "Verify caller identity through official channels", "Report scam numbers to community database", "Caller ID authentication (STIR/SHAKEN)", "Block numbers after verified reports"], ["Community scam reports", "Phone carrier logs", "Customer complaint records"]),
                ("FZ-T041", "FZ-TA005", "Phishing / Smishing Campaign", TechniqueStatus.ACTIVE, "Mass SMS or email campaign impersonating a legitimate institution to trick recipients into clicking malicious links, entering credentials, or installing spyware. Smishing (SMS phishing) is especially prevalent in mobile money.", ["community_intel", "machine_learning"], ["SMS contains shortened URL", "Message claims account will be suspended", "Link domain resembles but differs from official", "Message creates false urgency", "Multiple identical reports from different users"], ["Register and monitor fraudulent domains", "Block SMS with known phishing links", "Educate users about phishing", "Report phishing URLs to takedown services", "Implement DMARC for email domains"], ["Community reports", "DNS records", "Takedown service feeds"]),
                ("FZ-T042", "FZ-TA002", "Fake Loan / Advance Fee Fraud", TechniqueStatus.ACTIVE, "Fraudster offers quick loan with low interest, requiring an upfront processing fee. Once fee is paid via mobile money, the fraudster disappears. Extremely common in Zambia and across Africa.", ["community_intel", "machine_learning"], ["Unsolicited loan offer via SMS/WhatsApp", "Requires advance fee before disbursement", "No physical office or website", "Pressure to pay fee quickly", "Loan terms too good to be true"], ["Cross-reference lender with BoZ registry", "Community reports on phone number", "Educate public on advance fee scams", "Alert on 'registration fee' patterns", "Flag numbers claiming to offer loans"], ["Community scam reports", "Bank of Zambia licensed lender registry"]),
                ("FZ-T043", "FZ-TA005", "Investment / Ponzi Scheme", TechniqueStatus.ACTIVE, "Promises of unrealistically high returns on investment. Early investors are paid with new investors' funds (Ponzi). Mobile money is the preferred collection channel for these schemes in Zambia.", ["community_intel", "case_analysis"], ["Guaranteed returns >10% monthly", "Payment required via mobile money", "No regulated prospectus", "Referral-based recruitment model", "Pressure to reinvest proceeds"], ["Cross-reference with SEC registry", "Community report analysis", "Flag pattern of reinvestment", "Monitor fan-out collection accounts", "Coordinate with financial intelligence"], ["SEC registered schemes list", "Community reports", "Transaction patterns"]),
                ("FZ-T044", "FZ-TA005", "Romance / Trust-Building Scam", TechniqueStatus.ACTIVE, "Fraudster builds romantic relationship with victim through dating apps or social media, then fabricates emergencies requiring urgent financial help. Victim sends money via mobile money.", ["community_intel", "osint"], ["Relationship conducted entirely online", "Excuses to avoid video calls", "Requests for money after weeks of trust-building", "Stories of medical emergencies or travel", "Never able to meet in person"], ["Reverse image search profile photos", "Verify identity before sending money", "Report fake profiles to platform", "Educate on romance scam red flags", "Community phone lookup before sending"], ["Social media platform reports", "Community scam reports", "OSINT tools"]),
                ("FZ-T050", "FZ-TA006", "Betting & Crypto Merchant Abuse", TechniqueStatus.ACTIVE, "Use of mobile money to fund illegal or unregulated betting and cryptocurrency platforms. These merchants often lack KYC, making them conduits for money laundering. Funds are deposited and then withdrawn to untraceable wallets.", ["machine_learning", "entity_resolution"], ["Recipient is known betting/crypto merchant", "High volume of small deposits", "Deposit followed by withdrawal to external wallet", "Merchant is unregistered", "Abnormal deposit frequency"], ["Flag betting and crypto merchant tx", "Require merchant licensing verification", "Set limits on gambling tx", "Monitor deposit-to-wallet patterns", "Block unregistered gambling merchants"], ["Merchant registry", "Transaction classification", "Licensing database"]),
                ("FZ-T051", "FZ-TA006", "Cross-Provider Arbitrage", TechniqueStatus.ACTIVE, "Exploiting differences in transaction limits, fees, or processing times between mobile money providers to move funds rapidly across networks, often to break transaction chains or avoid per-provider limits.", ["machine_learning"], ["Sender and receiver on different providers", "Amounts just below each provider's limit", "Chain of cross-provider tx", "Fee optimisation pattern", "Timing exploits slow cross-network settlement"], ["Monitor across-provider tx chains", "Standardise limits across providers", "Real-time settlement vs deferred alerts", "Cross-provider fraud intelligence sharing"], ["Multi-provider transaction data", "Provider limit schedules"]),
                ("FZ-T052", "FZ-TA006", "Cash-Out Pattern (Inbound → ATM)", TechniqueStatus.ACTIVE, "Fraudulent funds are deposited into a mobile money account, then immediately withdrawn from an ATM. This pattern is characteristic of mule operations and cash-out networks, bypassing digital transaction trails.", ["cash_out_detector", "graph_analyzer"], ["Inbound deposit followed by ATM withdrawal in <30 min", "Multiple accounts cash out at same ATM", "ATM withdrawals during off-hours", "Even withdrawal amounts (K500, K1000)", "Account zeroed after withdrawal"], ["Detect inbound→ATM temporal pattern", "Flag accounts that immediately cash out", "Monitor ATM locations for clustering", "Alert on ATM withdrawal after deposit", "Coordinate with ATM network operators"], ["Transaction logs with channel info", "ATM withdrawal records", "Terminal location data"]),
                ("FZ-T053", "FZ-TA006", "Temporal Pattern Fraud (Same Amount/Hour)", TechniqueStatus.ACTIVE, "Regular, periodic transactions of the same amount at the same time — indicative of bot-driven fraud, salary diversion, or automated layering. Legitimate users rarely transact with such precise periodicity.", ["temporal_detector", "machine_learning"], ["Same amount every transaction", "Same hour every transaction", "Regular interval (e.g. daily, weekly)", "No variation in day of week", "Abnormal precision in timing"], ["Detect periodicity in tx patterns", "Flag automaton-like behaviour", "Investigate accounts with no tx variance", "Correlate with known bot patterns", "Require step-up auth for periodic tx"], ["Transaction timestamps", "Amount history per account", "Periodicity analysis"]),
                ("FZ-T054", "FZ-TA006", "Agent Wallet Layering", TechniqueStatus.ACTIVE, "Using mobile money agent wallets as intermediary hops to break transaction chains. Agents process high volumes, making it difficult to trace individual fraudulent transactions through their float accounts.", ["graph_analyzer", "velocity_engine"], ["Agent wallet in transaction chain", "Fraudulent tx routed through agent", "Agent volume spikes before fraud incident", "Multiple flagged accounts transacting with same agent", "Agent wallet as common intermediate node"], ["Flag agent wallets in fraud chains", "Monitor agent float velocity", "Require agent KYC & transaction reporting", "Audit agent transaction logs", "Implement agent transaction limits"], ["Agent registry", "Agent transaction logs", "Entity graph"]),
                ("FZ-T055", "FZ-TA006", "Bulk SIM Account Fabrication", TechniqueStatus.ACTIVE, "Mass registration of SIM cards using stolen or fabricated identities, enabling fraudsters to create numerous mobile money accounts. Uses a synthetic proxy detector until provider registration APIs are available.", ["bulk_sim_fabrication", "entity_resolution"], ["Sudden registration spike from same agent", "SIMs activated but no voice/data usage", "Phone numbers sequentially issued", "Registrations share same biometric", "Same address for multiple numbers"], ["Provider API integration for SIM registration checks", "Biometric verification at registration", "Limit SIMs per ID", "Audit agent registration patterns"], ["Device fingerprint", "IP address", "Transaction history", "SIM registration database", "Provider API — needs integration"]),
                ("FZ-T056", "FZ-TA006", "USSD Channel Exploitation", TechniqueStatus.ACTIVE, "Exploitation of USSD (Unstructured Supplementary Service Data) channels used for mobile money transactions. Uses synthetic channel/timing proxies until carrier session APIs are available.", ["ussd_exploitation", "velocity_engine"], ["Unauthorised USSD session initiation", "USSD code forwarding detected", "Social engineering for USSD PIN entry", "Session timeout manipulation", "SIM Toolkit abuse"], ["Carrier API integration for USSD session monitoring", "USSD session encryption", "Timeout enforcement", "USSD code allowlisting"], ["Payment method labels", "Transaction timestamps", "Device fingerprint", "USSD session logs — needs carrier API"]),
                ("FZ-T057", "FZ-TA006", "Cross-Border Mobile Money Abuse", TechniqueStatus.ACTIVE, "Use of mobile money to move funds across borders, exploiting differences in regulatory regimes, transaction limits, and monitoring capabilities between countries. Uses synthetic geo/corridor proxies until inter-provider data sharing is available.", ["cross_border_abuse", "impossible_travel"], ["Cross-border tx pattern", "Sender/receiver in different countries", "Tx amounts near cross-border reporting limits", "Currency arbitrage pattern", "Use of informal remittance corridors"], ["Cross-border transaction monitoring", "Inter-provider data sharing agreement", "Harmonised transaction limits", "SADC/COMESA regulatory coordination"], ["Location country", "Location city", "Currency", "Cross-border tx logs — limited availability"]),
            ]

            for tech_id, tact_id, name, status, desc, detections, indicators, mitigations, data_sources in techniques_data:
                technique = FraudTechnique(
                    id=str(uuid.uuid4()),
                    technique_id=tech_id,
                    tactic_id=tactic_map[tact_id].id,
                    name=name,
                    description=desc,
                    status=status,
                    detection_methods=detections,
                    indicators=indicators,
                    mitigations=mitigations,
                    data_sources=data_sources,
                )
                db.add(technique)
            await db.flush()

        scammer_entities = []
        for scammer in SCAMMER_PROFILES:
            entity = Entity(
                id=str(uuid.uuid4()),
                entity_type=EntityType.ACCOUNT,
                external_id=scammer["phone"],
                display_name=scammer["name"],
                is_flagged=True,
                risk_score=round(rng.uniform(0.7, 0.95), 3),
                attributes={"provider": scammer["provider"], "city": scammer["city"], "category": scammer["category"].value},
            )
            db.add(entity)
            scammer_entities.append(entity)
        await db.flush()

        scammer_phone_map = {s["phone"]: e for s, e in zip(SCAMMER_PROFILES, scammer_entities)}
        clean_entities = []
        for acc in CLEAN_ACCOUNTS:
            entity = Entity(
                id=str(uuid.uuid4()),
                entity_type=EntityType.ACCOUNT,
                external_id=acc["phone"],
                display_name=acc["name"],
                is_flagged=False,
                risk_score=round(rng.uniform(0.0, 0.15), 3),
                attributes={"provider": acc["provider"], "city": acc["city"]},
            )
            db.add(entity)
            clean_entities.append(entity)
        await db.flush()
        clean_phone_map = {a["phone"]: e for a, e in zip(CLEAN_ACCOUNTS, clean_entities)}

        # ── Community reports (300+) ──────────────────────────────────────────
        reports_created = 0
        for scammer in SCAMMER_PROFILES:
            num_reports = rng.randint(1, 4)
            for ri in range(num_reports):
                days = rng.randint(1, 90)
                cat_override = pick(CATEGORIES) if rng.random() < 0.3 else scammer["category"]
                report = ScamReport(
                    id=str(uuid.uuid4()),
                    phone_number=scammer["phone"],
                    category=cat_override,
                    description=_desc_for_category(cat_override),
                    reporter_email=f"reporter{rng.randint(1, 500)}@gmail.com" if rng.random() < 0.5 else None,
                    status=ReportStatus.VERIFIED if rng.random() < 0.75 else ReportStatus.PENDING,
                    upvotes=rng.randint(0, 15),
                    created_at=backdate(days_ago=days),
                    updated_at=backdate(days_ago=max(0, days - rng.randint(0, 3))),
                    evidence_urls=None,
                )
                db.add(report)
                reports_created += 1

                # Create phone entity for this scammer number
                phone_entity = Entity(
                    id=str(uuid.uuid4()),
                    entity_type=EntityType.PHONE,
                    external_id=scammer["phone"],
                    display_name=scammer["phone"],
                    is_flagged=True,
                    risk_score=0.9,
                )
                db.add(phone_entity)

                # Link account to phone
                rel = EntityRelationship(
                    id=str(uuid.uuid4()),
                    source_entity_id=scammer_phone_map[scammer["phone"]].id,
                    target_entity_id=phone_entity.id,
                    relationship_type="uses_phone",
                    strength=1.0,
                )
                db.add(rel)
        await db.flush()

        # ── Fraud transactions (120+) ─────────────────────────────────────────
        tx_ids = []
        for scammer in SCAMMER_PROFILES[:120]:
            num_tx = rng.randint(1, 3)
            for ti in range(num_tx):
                days = rng.randint(0, 14)
                hours = rng.randint(0, 23)
                amount = gen_amount(pick(["small", "medium", "large", "very_large"]))
                fraud_score = round(rng.uniform(0.65, 0.95), 3)
                anomaly_score = round(rng.uniform(0.3, 0.8), 3)
                velocity_score = round(rng.uniform(0.0, 0.7), 3)
                is_vpn = rng.random() < 0.4
                is_proxy = rng.random() < 0.3

                receiver = pick(SCAMMER_PROFILES[:80])["phone"]
                if receiver == scammer["phone"]:
                    receiver = SCAMMER_PROFILES[rng.randint(0, len(SCAMMER_PROFILES) - 1)]["phone"]

                risk = RiskLevel.CRITICAL if fraud_score >= 0.85 else RiskLevel.HIGH if fraud_score >= 0.75 else RiskLevel.MEDIUM
                status = TransactionStatus.FLAGGED if risk in (RiskLevel.HIGH, RiskLevel.CRITICAL) else TransactionStatus.APPROVED

                tx = Transaction(
                    id=str(uuid.uuid4()),
                    amount=amount,
                    currency="ZMW",
                    sender_account=scammer["phone"],
                    receiver_account=receiver,
                    sender_name=scammer["name"],
                    receiver_name=pick(LAST_NAMES),
                    merchant_category=pick(MERCHANT_CATS),
                    payment_method="mobile_money",
                    provider=scammer["provider"],
                    ip_address=f"196.{rng.randint(0, 255)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}",
                    location_city=scammer["city"],
                    location_country="ZM",
                    is_vpn=is_vpn,
                    is_proxy=is_proxy,
                    fraud_score=fraud_score,
                    anomaly_score=anomaly_score,
                    velocity_score=velocity_score,
                    risk_level=risk,
                    fraud_reasons=[f"Community report match - {scammer['category'].value.replace('_', ' ')}", f"Score {fraud_score:.0%} exceeds threshold"],
                    status=status,
                    is_fraud_confirmed=rng.random() < 0.3 if status == TransactionStatus.FLAGGED else None,
                    model_version="1.0.0",
                    processing_time_ms=rng.randint(15, 120),
                    created_at=backdate(days_ago=days, hours_ago=hours),
                    updated_at=backdate(days_ago=days, hours_ago=max(0, hours - rng.randint(0, 2))),
                )
                db.add(tx)
                tx_ids.append(tx.id)
        await db.flush()

        # ── Clean transactions (50+) ──────────────────────────────────────────
        for clean in CLEAN_ACCOUNTS:
            num_tx = rng.randint(1, 2)
            for ti in range(num_tx):
                days = rng.randint(0, 14)
                hours = rng.randint(6, 22)
                amount = gen_amount(pick(["small", "medium"]))
                fraud_score = round(rng.uniform(0.0, 0.2), 3)
                anomaly_score = round(rng.uniform(0.0, 0.15), 3)
                velocity_score = round(rng.uniform(0.0, 0.1), 3)

                receiver = pick(CLEAN_ACCOUNTS)["phone"]
                if receiver == clean["phone"]:
                    receiver = CLEAN_ACCOUNTS[rng.randint(0, len(CLEAN_ACCOUNTS) - 1)]["phone"]

                tx = Transaction(
                    id=str(uuid.uuid4()),
                    amount=amount,
                    currency="ZMW",
                    sender_account=clean["phone"],
                    receiver_account=receiver,
                    sender_name=clean["name"],
                    receiver_name=pick(LAST_NAMES),
                    merchant_category=pick(MERCHANT_CATS[:5]),
                    payment_method="mobile_money",
                    provider=clean["provider"],
                    ip_address=f"196.{rng.randint(0, 255)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}",
                    location_city=clean["city"],
                    location_country="ZM",
                    is_vpn=False,
                    is_proxy=False,
                    fraud_score=fraud_score,
                    anomaly_score=anomaly_score,
                    velocity_score=velocity_score,
                    risk_level=RiskLevel.LOW,
                    fraud_reasons=[],
                    status=TransactionStatus.APPROVED,
                    is_fraud_confirmed=False,
                    model_version="1.0.0",
                    processing_time_ms=rng.randint(10, 80),
                    created_at=backdate(days_ago=days, hours_ago=hours),
                    updated_at=backdate(days_ago=days, hours_ago=hours),
                )
                db.add(tx)
        await db.flush()

        # ── Entity resolution links for fraud transactions ────────────────────
        result = await db.execute(select(Transaction).where(Transaction.risk_level.in_([RiskLevel.HIGH, RiskLevel.CRITICAL])))
        flagged_txs = list(result.scalars().all())
        for tx in flagged_txs:
            sender_entity = await db.scalar(
                select(Entity).where(Entity.entity_type == EntityType.ACCOUNT, Entity.external_id == tx.sender_account)
            )
            receiver_entity = await db.scalar(
                select(Entity).where(Entity.entity_type == EntityType.ACCOUNT, Entity.external_id == tx.receiver_account)
            )
            if sender_entity and receiver_entity:
                existing = await db.scalar(
                    select(EntityRelationship).where(
                        EntityRelationship.source_entity_id == sender_entity.id,
                        EntityRelationship.target_entity_id == receiver_entity.id,
                        EntityRelationship.relationship_type == "transacts_with",
                    )
                )
                if not existing:
                    rel = EntityRelationship(
                        id=str(uuid.uuid4()),
                        source_entity_id=sender_entity.id,
                        target_entity_id=receiver_entity.id,
                        relationship_type="transacts_with",
                        strength=1.0,
                    )
                    db.add(rel)
        await db.flush()

        # ── Cases (30+) with alerts ───────────────────────────────────────────
        case_groups = [flagged_txs[i:i + rng.randint(2, 5)] for i in range(0, min(len(flagged_txs), 120), rng.randint(3, 6))]
        for group in case_groups[:35]:
            if len(group) < 2:
                continue
            primary_tx = group[0]
            total_amount = sum(t.amount for t in group)
            suspect_set = list({t.sender_account for t in group} | {t.receiver_account for t in group})
            subject = pick(list({t.sender_account for t in group}))

            case_id = str(uuid.uuid4())
            case_number = f"FS-{datetime.utcnow().year}-{rng.randint(10000, 99999)}"
            priority = pick([CasePriority.CRITICAL, CasePriority.HIGH, CasePriority.MEDIUM])
            created = min(t.created_at for t in group)

            case = Case(
                id=case_id,
                case_number=case_number,
                title=f"Suspicious activity on account {subject[:8]}***",
                description=f"Case involving {len(group)} suspicious transactions totaling K{total_amount:,.0f}. "
                           f"Subject account {subject} linked to {len(suspect_set)} suspect entities. "
                           f"Pattern suggests {pick(['structured fraud ring', 'money mule operations', 'account takeover campaign', 'phishing payout network', 'investment scam collection'])}.",
                status=pick([CaseStatus.OPEN, CaseStatus.INVESTIGATING, CaseStatus.ESCALATED, CaseStatus.PENDING_EVIDENCE]),
                priority=priority,
                subject_account=subject,
                suspect_accounts=suspect_set[:8],
                tags=pick([["fraud_ring", "high_value"], ["account_takeover"], ["phishing"], ["money_laundering"], ["investment_scam"]]),
                total_amount_at_risk=total_amount,
                transaction_count=len(group),
                created_at=created,
                updated_at=max(t.updated_at for t in group),
            )
            db.add(case)

            for tx in group:
                alert_type = pick([
                    AlertType.HIGH_RISK_TRANSACTION, AlertType.VELOCITY_BREACH,
                    AlertType.FRAUD_RING, AlertType.ANOMALY_DETECTED,
                    AlertType.LARGE_TRANSACTION, AlertType.UNUSUAL_LOCATION,
                ])
                alert_title = {
                    AlertType.VELOCITY_BREACH: f"Velocity breach on account {tx.sender_account[:8]}***",
                    AlertType.FRAUD_RING: f"Fraud ring activity: {tx.sender_account[:8]}***",
                    AlertType.ANOMALY_DETECTED: f"Statistical anomaly: K{tx.amount:,.0f} transaction",
                    AlertType.LARGE_TRANSACTION: f"Large transaction: K{tx.amount:,.0f}",
                    AlertType.UNUSUAL_LOCATION: f"Unusual location: {tx.sender_account[:8]}***",
                    AlertType.HIGH_RISK_TRANSACTION: f"High-risk transaction ({tx.fraud_score:.0%})",
                }.get(alert_type, "Fraud alert")

                priority_num = 1 if tx.fraud_score and tx.fraud_score >= 0.9 else 2 if tx.fraud_score and tx.fraud_score >= 0.75 else 3

                alert = Alert(
                    id=str(uuid.uuid4()),
                    transaction_id=tx.id,
                    case_id=case_id,
                    alert_type=alert_type,
                    status=pick([AlertStatus.OPEN, AlertStatus.INVESTIGATING]),
                    fraud_score=tx.fraud_score or 0.85,
                    priority=priority_num,
                    title=alert_title,
                    description=f"Transaction K{tx.amount:,.0f} from {tx.sender_account[:8]}*** to {tx.receiver_account[:8]}*** scored {tx.fraud_score:.0%}. Risk level: {tx.risk_level.value if tx.risk_level else 'unknown'}.",
                    alert_metadata={
                        "transaction_amount": tx.amount,
                        "currency": "ZMW",
                        "sender": tx.sender_account,
                        "receiver": tx.receiver_account,
                    },
                    created_at=tx.created_at,
                    updated_at=tx.updated_at,
                )
                db.add(alert)
        await db.flush()

        # ── Investigative notes for some cases ────────────────────────────────
        all_cases = (await db.execute(select(Case))).scalars().all()
        for c in all_cases[:20]:
            for ni in range(rng.randint(1, 4)):
                note = CaseNote(
                    id=str(uuid.uuid4()),
                    case_id=c.id,
                    author_name=pick(["Alice Kamanga (Analyst)", "Brian Mulenga (Sr. Analyst)", "Catherine Zulu (Investigator)"]),
                    content=pick([
                        f"Initial review completed. Found {rng.randint(2, 6)} additional linked accounts.",
                        f"Requested call detail records from provider for account {c.subject_account}.",
                        f"Cross-referenced with community database — {rng.randint(1, 3)} matching reports found.",
                        f"Notified financial intelligence unit. Awaiting response.",
                        "Escalated to senior analyst for review. Recommended account freeze.",
                        f"Discovered {rng.randint(1, 5)} more suspicious transactions in the same pattern.",
                        "Preparing SAR (Suspicious Activity Report) for FIC submission.",
                        f"Entity link analysis shows connection to {rng.randint(2, 5)} other flagged accounts.",
                        "Reviewing device fingerprint data for account takeover indicators.",
                        "Interviewed victim — confirms unauthorized transactions. Case progressing.",
                    ]),
                    created_at=backdate(days_ago=rng.randint(0, 10), hours_ago=rng.randint(0, 12)),
                )
                db.add(note)
        await db.commit()
