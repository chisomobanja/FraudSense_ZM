"""
Seed the fraud technique registry (TTP matrix) with all FZ-TXXX techniques.
Idempotent: skips if techniques already exist.
"""
import asyncio
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models.technique import FraudTactic, FraudTechnique, FraudTechniqueDetection, TechniqueStatus


TACTICS = [
    {
        "tactic_id": "FZ-TA001",
        "name": "Identity & Account Manipulation",
        "description": "Techniques that compromise or fabricate user identities and accounts. Zambia recorded Africa's highest account creation fraud rate (13.7%) in 2025 (TransUnion). SIM swap is cited as the most common mobile money fraud type (UNZA, 2024).",
        "order": 1,
    },
    {
        "tactic_id": "FZ-TA002",
        "name": "Transaction Abuse",
        "description": "Techniques that exploit transaction mechanisms for illicit gain. The FIC (2024) flagged mobile money agent wallets used to 'create transaction layers that conceal the true origin of funds.' BoZ recorded K300M in DFS fraud (2020-2026).",
        "order": 2,
    },
    {
        "tactic_id": "FZ-TA003",
        "name": "Obfuscation",
        "description": "Techniques used to hide or mask fraudulent activity. Golden Top syndicate used 13,000+ SIM cards operating from a single location. ZICTA deactivated 2.1M fraudulently registered SIMs to combat obfuscation.",
        "order": 3,
    },
    {
        "tactic_id": "FZ-TA004",
        "name": "Collusion & Networks",
        "description": "Techniques involving coordinated networks of accounts or entities. Real cases: 22 Chinese nationals sentenced for running a 77-person fraud syndicate (AP, 2024), K30M banking fraud ring of 6 men (Lusaka Times, 2026).",
        "order": 4,
    },
    {
        "tactic_id": "FZ-TA005",
        "name": "Social Engineering",
        "description": "Techniques that manipulate people into facilitating fraud. #1 scam category in Zambia (FraudAlert, 2025). 79% of Zambians targeted in 2024 (TransUnion). Smishing (35%), phishing (32%), vishing (26%) are the primary vectors.",
        "order": 5,
    },
    {
        "tactic_id": "FZ-TA006",
        "name": "Platform Abuse",
        "description": "Techniques that exploit platform features or policies. Mobile money transaction values reached K452B in 2023 (ZICTA). High-volume platforms create abuse surface area for betting/gambling cash-out and cross-provider laundering.",
        "order": 6,
    },
]

TECHNIQUES = [
    # FZ-TA001: Identity & Account Manipulation
    {
        "technique_id": "FZ-T001",
        "tactic_id": "FZ-TA001",
        "name": "Account Takeover (ATO)",
        "description": "Attacker gains unauthorized access to a legitimate user's account to initiate fraudulent transactions. Real case: ABSA client lost K2.8M via SIM swap combined with fraudulent online banking (News Diggers, May 2025). Common pattern: fraudster obtains victim's PIN/OTP through social engineering, then drains wallet.",
        "status": "active",
        "detection_methods": ["behavioral_model", "anomaly_detector"],
        "indicators": ["login from new device after SIM change", "password reset followed by large tx", "amount/time pattern deviation from baseline"],
        "mitigations": ["multi-factor authentication", "behavioral profiling", "SIM change cooling period"],
        "data_sources": ["transaction_history", "device_fingerprint", "provider_api"],
    },
    {
        "technique_id": "FZ-T002",
        "tactic_id": "FZ-TA001",
        "name": "Synthetic Identity",
        "description": "Fraudster creates a fake identity using a combination of real and fabricated information to open accounts. Zambia recorded 13.7% suspected fraud at account creation — highest in Africa (TransUnion, 2025). FIC reports shell companies used to open bank accounts for money laundering.",
        "status": "active",
        "detection_methods": ["xgboost", "entity_resolution"],
        "indicators": ["no prior transaction history", "new device fingerprint", "account created recently with minimal KYC"],
        "mitigations": ["enhanced identity verification", "multi-layer KYC checks", "velocity limits on new accounts"],
        "data_sources": ["account_history", "device_fingerprint", "entity_graph"],
    },
    {
        "technique_id": "FZ-T003",
        "tactic_id": "FZ-TA001",
        "name": "Device Spoofing",
        "description": "Fraudster manipulates device identifiers to appear as multiple distinct users or evade device bans. Golden Top syndicate used 13,000+ SIM cards in a single operation (AP, 2024). ZICTA deactivated 2.1M fraudulently registered SIMs (2022). Pre-registered SIM cards are sold on the black market for fraud.",
        "status": "active",
        "detection_methods": ["entity_resolution"],
        "indicators": ["same device linked to many accounts", "SIM card registered to different name than user", "bulk SIM registration under single NRC"],
        "mitigations": ["device fingerprinting", "entity link analysis", "SIM registration enforcement"],
        "data_sources": ["device_fingerprint", "entity_relationships", "sim_registration_db"],
    },
    {
        "technique_id": "FZ-T004",
        "tactic_id": "FZ-TA001",
        "name": "SIM Swap",
        "description": "Attacker convinces mobile network provider to transfer a victim's phone number to a SIM card they control, gaining access to SMS-based authentication. Most common mobile money fraud type in Zambia (UNZA study, 2024). Real case: ABSA K2.8M theft facilitated by illegal Airtel SIM replacement (News Diggers, 2025). ZICTA now restricts SIM registration to 10 per person and blocks 90,000 fraud-linked SIMs annually.",
        "status": "active",
        "detection_methods": ["sim_swap_detector", "behavioral_model"],
        "indicators": ["sudden loss of network service", "SIM change notification from provider", "tx from new device immediately after SIM change", "multiple SIM swaps on same identity"],
        "mitigations": ["SIM change alerts via secondary channel", "provider API integration", "cooling period after SIM change", "in-person verification for SIM replacement"],
        "data_sources": ["transaction_history", "device_fingerprint", "ip_address", "provider_api", "network_events", "sim_change_logs"],
    },
    {
        "technique_id": "FZ-T005",
        "tactic_id": "FZ-TA001",
        "name": "New Account Fraud",
        "description": "Fraudster opens a new account with the intent of immediately using it for fraudulent transactions before detection. 13.7% account creation fraud rate (TransUnion 2025, highest in Africa). New accounts are often used as mule accounts for receiving and forwarding stolen funds within hours of creation.",
        "status": "active",
        "detection_methods": ["xgboost", "behavioral_model"],
        "indicators": ["account age < 24 hours", "first transaction is high-value or inbound-only", "no gradual activity build-up"],
        "mitigations": ["graduated transaction limits for new accounts", "new account velocity checks", "enhanced identity verification"],
        "data_sources": ["account_creation_date", "transaction_history", "kyc_data"],
    },
    # FZ-TA002: Transaction Abuse
    {
        "technique_id": "FZ-T010",
        "tactic_id": "FZ-TA002",
        "name": "Velocity Breach",
        "description": "Unusually high number of transactions from an account within a short time window. FIC flagged mobile money agent wallets for 'unusually high funds transfers' used to layer illicit funds (FIC Trends Report, 2024). Real case: K25M moved through multiple MTN wallets in 3 days via push-pull account interception.",
        "status": "active",
        "detection_methods": ["velocity_engine"],
        "indicators": ["5+ tx in 2 minutes", "10+ tx in 10 minutes", "20+ tx in 1 hour", "50+ tx in 24 hours"],
        "mitigations": ["rate limiting on agent wallets", "transaction queuing", "temporary account suspension"],
        "data_sources": ["real-time_transaction_stream", "redis_counters"],
    },
    {
        "technique_id": "FZ-T011",
        "tactic_id": "FZ-TA002",
        "name": "Structuring / Smurfing",
        "description": "Breaking large transactions into smaller amounts to avoid detection thresholds. FIC (2024): mobile money wallets 'create transaction layers that conceal the true origin of funds.' Agent wallets with higher limits are specifically targeted for structuring operations.",
        "status": "active",
        "detection_methods": ["xgboost", "graph_analyzer"],
        "indicators": ["multiple tx just below reporting threshold", "linked accounts receiving split amounts", "same pattern across accounts", "agent wallet used for non-business tx"],
        "mitigations": ["aggregate amount monitoring", "entity link analysis", "cross-account pattern detection"],
        "data_sources": ["transaction_history", "entity_graph"],
    },
    {
        "technique_id": "FZ-T012",
        "tactic_id": "FZ-TA002",
        "name": "Round Amount Laundering",
        "description": "Transactions in round amounts (e.g., multiples of 100). Demoted: not a distinct Zambia pattern — real fraud uses varied amounts (K8,198 median loss). Retained as sub-pattern of structuring.",
        "status": "available",
        "detection_methods": ["xgboost"],
        "indicators": ["amount % 100 == 0", "consistent round amounts across multiple tx"],
        "mitigations": ["round amount flagging", "pattern matching"],
        "data_sources": ["transaction_amount"],
    },
    {
        "technique_id": "FZ-T013",
        "tactic_id": "FZ-TA002",
        "name": "Micro-transaction Probe",
        "description": "Very small transactions used to test account validity or probe system defenses before larger fraud. Golden Top syndicate used scripted low-value probes before escalating (AP, 2024). Common in SIM swap attacks where fraudster tests access with small tx before draining.",
        "status": "active",
        "detection_methods": ["xgboost"],
        "indicators": ["amount < 5 ZMW", "multiple micro-tx to different accounts from same sender"],
        "mitigations": ["micro-tx flagging", "account verification requirements"],
        "data_sources": ["transaction_amount"],
    },
    {
        "technique_id": "FZ-T014",
        "tactic_id": "FZ-TA002",
        "name": "Large Value Extraction",
        "description": "Single large transaction exceeding typical usage patterns, often the payout step of a fraud campaign. Real cases: K2.8M (ABSA, 2025), K25M (MTN-Stanbic, 2022), K30M (mobile banking fraud ring, 2026, Lusaka Times). Median victim loss is K8,198 (TransUnion, 2025).",
        "status": "active",
        "detection_methods": ["xgboost", "alert_service"],
        "indicators": ["amount > 10,000 ZMW", "amount significantly above account average", "first large tx from new device"],
        "mitigations": ["large tx approval workflow", "cooling periods", "manual review triggers"],
        "data_sources": ["transaction_amount", "account_history"],
    },
    # FZ-TA003: Obfuscation
    {
        "technique_id": "FZ-T020",
        "tactic_id": "FZ-TA003",
        "name": "VPN / Proxy Routing",
        "description": "Using VPNs or proxy servers to mask the true origin of a transaction. Large syndicates like Golden Top (22 Chinese nationals sentenced, AP 2024) operated call centres using VPNs to mask their locations while running scripted scams targeting Zambians, Singapore, Peru, and UAE.",
        "status": "active",
        "detection_methods": ["xgboost"],
        "indicators": ["is_vpn flag", "is_proxy flag", "IP from known VPN range", "multiple accounts from same IP with different geos"],
        "mitigations": ["VPN detection", "geo-blocking high-risk regions", "additional auth for VPN users"],
        "data_sources": ["ip_address", "vpn_database", "ip_geolocation"],
    },
    {
        "technique_id": "FZ-T021",
        "tactic_id": "FZ-TA003",
        "name": "Off-Hours Operation",
        "description": "Fraudulent transactions conducted outside normal business hours (23:00–05:00). Smishing campaigns frequently send fraudulent SMS overnight to catch victims off-guard (Zimba et al, 2024). Automated script behaviour often runs on schedules outside human patterns.",
        "status": "active",
        "detection_methods": ["xgboost", "behavioral_model"],
        "indicators": ["transaction time between 23:00 and 05:00", "no prior history of night tx", "batch of micro-tx at same off-hour timestamp"],
        "mitigations": ["time-based flagging", "enhanced verification during off-hours"],
        "data_sources": ["transaction_timestamp"],
    },
    {
        "technique_id": "FZ-T022",
        "tactic_id": "FZ-TA003",
        "name": "Geographic Anomaly",
        "description": "Transaction originates from a location inconsistent with the account holder's known geographic patterns. Golden Top syndicate ran operations from Lusaka's upmarket Roma suburb while targeting international victims. Cross-border mobile money flows flagged by FIC as high-risk.",
        "status": "active",
        "detection_methods": ["alert_service"],
        "indicators": ["unusual city/country for account", "tx from high-risk jurisdiction", "mobile money cross-border tx"],
        "mitigations": ["geo-fencing", "location-based verification", "risk scoring by region"],
        "data_sources": ["ip_geolocation", "account_location_history"],
    },
    {
        "technique_id": "FZ-T023",
        "tactic_id": "FZ-TA003",
        "name": "Account Hopping",
        "description": "Moving between accounts with the same prefix pattern, suggesting batch-created accounts by the same fraudster. Multi-account fraudsters use batches of prepaid SIMs registered under stolen NRCs to cycle through accounts before detection.",
        "status": "active",
        "detection_methods": ["xgboost"],
        "indicators": ["sender_account[:3] == receiver_account[:3]", "accounts from same batch prefix", "rapid cycling across multiple accounts"],
        "mitigations": ["prefix pattern detection", "batch account creation flagging"],
        "data_sources": ["account_numbers", "account_creation_records"],
    },
    {
        "technique_id": "FZ-T024",
        "tactic_id": "FZ-TA003",
        "name": "Impossible Travel",
        "description": "Two transactions from the same account in locations too far apart to be physically possible within the time elapsed. Relevant for Zambia's context where domestic travel between provinces (e.g., Lusaka to Copperbelt) takes 4+ hours by road.",
        "status": "active",
        "detection_methods": ["impossible_travel"],
        "indicators": ["geo-distance / time delta exceeds travel speed", "successive tx from distant cities"],
        "mitigations": ["location velocity checks", "session-based geo-tracking"],
        "data_sources": ["gps_coordinates", "ip_geolocation", "transaction_timestamps"],
    },
    # FZ-TA004: Collusion & Networks
    {
        "technique_id": "FZ-T030",
        "tactic_id": "FZ-TA004",
        "name": "Fraud Ring Detection",
        "description": "Detection of closely connected groups of accounts engaging in coordinated fraudulent activity. Real cases: 22 Chinese nationals sentenced 7-11 years for running a 77-person fraud ring from Lusaka's Roma suburb (AP, June 2024). Six men orchestrated K30M mobile banking fraud using forged documents and insider access (Lusaka Times, 2026). Auteri Jewellers pyramid scheme involved 20,000+ participants (Zambia Monitor, 2026).",
        "status": "active",
        "detection_methods": ["graph_analyzer"],
        "indicators": ["dense subgraph of mutual transactions", "connected component of 3+ accounts", "shared IP/device across accounts"],
        "mitigations": ["network analysis", "ring account freezing", "pattern-based blocking"],
        "data_sources": ["transaction_graph", "entity_relationships"],
    },
    {
        "technique_id": "FZ-T031",
        "tactic_id": "FZ-TA004",
        "name": "Money Mule Network",
        "description": "Accounts acting as intermediate hops for funds. 24% of Zambian fraud victims lost money to mule scams (TransUnion, 2025). Account creation fraud feeds mule networks — criminals open accounts using stolen NRCs and use them as pass-through accounts. FIC: mobile money agent wallets used to layer funds across multiple accounts.",
        "status": "active",
        "detection_methods": ["graph_analyzer"],
        "indicators": ["betweenness centrality > 0.3", "high incoming and outgoing volume with low balance retention", "account created with minimal KYC followed by high pass-through volume"],
        "mitigations": ["centrality monitoring", "mule account flagging", "velocity limits on pass-through"],
        "data_sources": ["transaction_graph", "entity_relationships"],
    },
    {
        "technique_id": "FZ-T032",
        "tactic_id": "FZ-TA004",
        "name": "Fan-Out Collection",
        "description": "Single account receiving from many distinct senders, indicating a collection point for fraud proceeds. Typical pattern in Ponzi schemes (Auteri Jewellers: single operator account collecting from 20,000 participants). Also seen in agent float collection networks.",
        "status": "active",
        "detection_methods": ["graph_analyzer"],
        "indicators": ["high in-degree", "many small deposits from unique senders"],
        "mitigations": ["in-degree monitoring", "receiving account limits"],
        "data_sources": ["transaction_graph"],
    },
    {
        "technique_id": "FZ-T033",
        "tactic_id": "FZ-TA004",
        "name": "Layered Transactions",
        "description": "Funds passed through multiple accounts to obscure the trail. FIC identified MVTS providers used to create 'transaction layers that conceal the true origin of funds.' K25M MTN-Stanbic case: funds moved through multiple agent wallets across Lusaka suburbs before withdrawal.",
        "status": "active",
        "detection_methods": ["case_analysis"],
        "indicators": ["accounts appearing as both sender and receiver", "3+ hop transaction chains", "tx through multiple providers in sequence"],
        "mitigations": ["transaction chain analysis", "beneficial ownership tracing"],
        "data_sources": ["transaction_graph", "case_notes"],
    },
    {
        "technique_id": "FZ-T034",
        "tactic_id": "FZ-TA004",
        "name": "Flagged Neighbor Proximity",
        "description": "Account connected to multiple already-flagged suspicious accounts, elevating its own risk. Critical for identifying mule accounts that are one hop removed from known fraudsters.",
        "status": "active",
        "detection_methods": ["graph_analyzer"],
        "indicators": ["3+ neighbors flagged as suspicious", "proximity to known bad actors within 2 hops"],
        "mitigations": ["neighborhood risk scoring", "proximity-based alerting"],
        "data_sources": ["entity_graph", "alert_history"],
    },
    {
        "technique_id": "FZ-T035",
        "tactic_id": "FZ-TA004",
        "name": "Merchant Collusion",
        "description": "Merchant accounts colluding with fraudsters to process fraudulent transactions or launder money. FIC flagged betting/gambling merchants used as cash-out channels. Agent fraud cases (Chingola: K97K gambled on Aviator) demonstrate merchant platform abuse for laundering.",
        "status": "active",
        "detection_methods": ["merchant_collusion"],
        "indicators": ["merchant account linked to suspicious accounts", "unusual merchant transaction patterns", "merchant tx volume inconsistent with business type"],
        "mitigations": ["merchant onboarding KYC", "merchant transaction monitoring", "merchant network analysis"],
        "data_sources": ["merchant_profiles", "merchant_transactions", "entity_graph"],
    },
    # FZ-TA005: Social Engineering
    {
        "technique_id": "FZ-T040",
        "tactic_id": "FZ-TA005",
        "name": "Impersonation Scam",
        "description": "Fraudster posing as a trusted entity (bank, family member, official) to trick victim into sending money.",
        "status": "active",
        "detection_methods": ["community_intel"],
        "indicators": ["phone number in community scam reports", "impersonation category match"],
        "mitigations": ["community report publishing", "phone number reputation checks", "public awareness"],
        "data_sources": ["community_reports", "phone_number_reputation"],
    },
    {
        "technique_id": "FZ-T041",
        "tactic_id": "FZ-TA005",
        "name": "Phishing Campaign",
        "description": "Mass messaging campaign attempting to steal credentials or personal information via deceptive links or forms.",
        "status": "active",
        "detection_methods": ["community_intel"],
        "indicators": ["phishing category match", "multiple reports with same description pattern"],
        "mitigations": ["take-down coordination", "blocklist distribution", "user education"],
        "data_sources": ["community_reports", "reported_urls"],
    },
    {
        "technique_id": "FZ-T042",
        "tactic_id": "FZ-TA005",
        "name": "Fake Loan Scam",
        "description": "Fraudster offers fake loans requiring upfront fees, then disappears once payment is made.",
        "status": "active",
        "detection_methods": ["community_intel"],
        "indicators": ["loan_fraud category match", "upfront fee requests", "unsolicited loan offers"],
        "mitigations": ["loan provider verification", "community reporting", "upfront fee flagging"],
        "data_sources": ["community_reports", "phone_number_reputation"],
    },
    {
        "technique_id": "FZ-T043",
        "tactic_id": "FZ-TA005",
        "name": "Investment / Ponzi Scheme",
        "description": "Fraudulent investment opportunity promising unrealistic returns, paying early investors with new investor funds.",
        "status": "active",
        "detection_methods": ["community_intel", "case_analysis"],
        "indicators": ["investment_scam category match", "guaranteed high returns", "pyramid payment structure"],
        "mitigations": ["investment scheme monitoring", "multi-report correlation", "regulatory reporting"],
        "data_sources": ["community_reports", "case_analysis", "transaction_patterns"],
    },
    # FZ-TA006: Platform Abuse
    {
        "technique_id": "FZ-T050",
        "tactic_id": "FZ-TA006",
        "name": "High-Risk Merchant Abuse",
        "description": "Using legitimate platform features through high-risk merchant categories (betting, crypto) to launder money.",
        "status": "active",
        "detection_methods": ["xgboost"],
        "indicators": ["merchant category is betting_gambling or crypto_exchange", "tx to high-risk merchants"],
        "mitigations": ["high-risk merchant monitoring", "category-specific limits", "enhanced due diligence"],
        "data_sources": ["merchant_category", "merchant_profiles"],
    },
    {
        "technique_id": "FZ-T051",
        "tactic_id": "FZ-TA006",
        "name": "Cross-Provider Arbitrage",
        "description": "Exploiting differences in fraud detection or fee structures across mobile money providers to launder funds.",
        "status": "active",
        "detection_methods": ["xgboost"],
        "indicators": ["z-score deviation from population mean", "cross-provider tx chains"],
        "mitigations": ["cross-provider monitoring", "shared fraud intelligence"],
        "data_sources": ["provider_data", "transaction_zscore"],
    },
    {
        "technique_id": "FZ-T052",
        "tactic_id": "FZ-TA006",
        "name": "Cash-Out Pattern",
        "description": "Moving funds through accounts specifically to convert mobile money to cash via ATM or agent withdrawals.",
        "status": "active",
        "detection_methods": ["cash_out_detector"],
        "indicators": ["rapid in-then-out tx pattern", "ATM/agent withdrawal after mobile money deposit", "mule account behavior"],
        "mitigations": ["withdrawal monitoring", "cash-out velocity limits", "agent transaction tracking"],
        "data_sources": ["atm_transactions", "agent_transactions", "withdrawal_records"],
    },
    {
        "technique_id": "FZ-T053",
        "tactic_id": "FZ-TA006",
        "name": "Temporal Pattern Matching",
        "description": "Fraudulent transactions occurring at regular intervals, same amounts, or same time patterns characteristic of automated scripts.",
        "status": "active",
        "detection_methods": ["temporal_detector"],
        "indicators": ["same amount at same time daily", "regular interval tx", "automated pattern detection"],
        "mitigations": ["periodicity detection", "scripted behavior flagging", "pattern-based blocking"],
        "data_sources": ["transaction_timestamps", "amount_history"],
    },
    # FZ-TA006: Platform Abuse (continued)
    {
        "technique_id": "FZ-T054",
        "tactic_id": "FZ-TA006",
        "name": "Agent Wallet Layering",
        "description": "Exploiting mobile money agent wallets (which have higher transaction limits than consumer wallets) to layer and structure illicit funds. FIC (2024) flagged agent wallets for 'unusually high funds transfer volumes' used to 'create transaction layers that conceal the true origin of funds.' Real case: K25M moved through multiple MTN agent wallets in Lusaka over 3 days before withdrawal at Stanbic.",
        "status": "active",
        "detection_methods": ["graph_analyzer", "velocity_engine"],
        "indicators": ["agent wallet tx volume significantly above peer average", "funds pass through agent wallet with no float retention", "agent wallet used as intermediate hop in transaction chains", "multiple agent wallets receiving from same source in sequence"],
        "mitigations": ["agent wallet tier monitoring", "daily volume caps on agent wallets", "agent transaction pattern profiling", "agent KYC enhancement"],
        "data_sources": ["transaction_graph", "agent_wallet_profiles", "velocity_counters"],
    },
    {
        "technique_id": "FZ-T055",
        "tactic_id": "FZ-TA006",
        "name": "Bulk SIM Account Fabrication",
        "description": "Mass registration of SIM cards under stolen or fabricated NRC (National Registration Card) numbers to create a pool of anonymous accounts for fraud operations. The Golden Top syndicate used 13,000+ SIM cards operating from a single Lusaka location (AP, 2024). ZICTA deactivated 2.1 million fraudulently registered SIMs and now restricts registrations to 10 per person. Pre-registered SIMs sold on the black market feed this technique.",
        "status": "active",
        "detection_methods": ["bulk_sim_fabrication", "entity_resolution"],
        "indicators": ["multiple accounts sharing same device fingerprint", "accounts registered in rapid succession from same IP", "SIM registration under different names but same handwriting/photo background", "accounts with no organic usage pattern before fraud activity"],
        "mitigations": ["SIM registration limits (10 per NRC)", "biometric SIM registration enforcement", "bulk registration anomaly detection", "NRC verification against national database"],
        "data_sources": ["device_fingerprint", "ip_address", "transaction_history", "sim_registration_db", "account_creation_logs", "nfc_biometric_data"],
    },
    {
        "technique_id": "FZ-T056",
        "tactic_id": "FZ-TA006",
        "name": "USSD Channel Exploitation",
        "description": "Attacks targeting the USSD channel — the primary mobile money interface in Zambia (MTN *126#, Airtel *121#, Zamtel *121#). Exploits include brute-force PIN attempts via automated USSD dialing, USSD session interception through rogue apps, timeout manipulation to authorize unintended transactions, and social engineering of users into dialing malicious USSD codes (*294# ATM skimming variant). 79% of Zambians targeted by mobile fraud (TransUnion 2024) with USSD-based phishing as a primary vector.",
        "status": "active",
        "detection_methods": ["ussd_exploitation", "velocity_engine"],
        "indicators": ["multiple failed PIN attempts via USSD", "USSD session duration anomalies", "concurrent USSD sessions from different devices on same account", "rapid USSD menu navigation consistent with scripting", "*294# or non-standard USSD codes dialed before transaction"],
        "mitigations": ["USSD rate limiting per account", "PIN lockout after N failed attempts", "USSD session timeout enforcement", "user education on malicious USSD codes", "carrier-grade USSD firewall"],
        "data_sources": ["payment_method", "transaction_timestamps", "device_fingerprint", "ussd_session_logs", "pin_attempt_history", "network_events", "carrier_api"],
    },
    {
        "technique_id": "FZ-T057",
        "tactic_id": "FZ-TA006",
        "name": "Cross-Border Mobile Money Abuse",
        "description": "Exploiting cross-border mobile money corridors to move illicit funds across Zambia's eight international borders (DRC, Tanzania, Malawi, Mozambique, Zimbabwe, Botswana, Namibia, Angola). FIC has flagged cross-border mobile money flows as high-risk for money laundering. Mobile money remittance corridors (e.g., Zambia-DRC along the Copperbelt) are used to layer funds beyond the reach of domestic transaction monitoring.",
        "status": "active",
        "detection_methods": ["cross_border_abuse", "impossible_travel"],
        "indicators": ["cross-border mobile money transfer", "transaction from border-region IP/geo", "account receiving inbound cross-border tx followed by rapid domestic cash-out", "round-trip pattern: outbound cross-border followed by inbound from different corridor"],
        "mitigations": ["cross-border transaction monitoring", "border region geo-velocity checks", "FIC cross-border reporting compliance", "SADC regional fraud intelligence sharing"],
        "data_sources": ["location_country", "location_city", "currency", "account_numbers", "cross_border_tx_logs", "ip_geolocation", "provider_api", "fic_reports"],
    },
]

DETECTIONS = [
    # FZ-T001 - Account Takeover
    {"technique_id": "FZ-T001", "engine_name": "behavioral_model", "rule_name": "elliptic_envelope", "score": 0.8},
    {"technique_id": "FZ-T001", "engine_name": "anomaly_detector", "rule_name": "isolation_forest", "score": 0.6},
    # FZ-T002 - Synthetic Identity
    {"technique_id": "FZ-T002", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.9},
    {"technique_id": "FZ-T002", "engine_name": "entity_resolution", "rule_name": "entity_graph", "score": 0.5},
    # FZ-T003 - Device Spoofing
    {"technique_id": "FZ-T003", "engine_name": "entity_resolution", "rule_name": "device_link_analysis", "score": 0.9},
    # FZ-T005 - New Account Fraud
    {"technique_id": "FZ-T005", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.7},
    {"technique_id": "FZ-T005", "engine_name": "behavioral_model", "rule_name": "elliptic_envelope", "score": 0.5},
    # FZ-T010 - Velocity Breach
    {"technique_id": "FZ-T010", "engine_name": "velocity_engine", "rule_name": "5_in_2min", "score": 0.9},
    {"technique_id": "FZ-T010", "engine_name": "velocity_engine", "rule_name": "10_in_10min", "score": 0.7},
    {"technique_id": "FZ-T010", "engine_name": "velocity_engine", "rule_name": "3_large_in_1hr", "score": 0.8},
    {"technique_id": "FZ-T010", "engine_name": "velocity_engine", "rule_name": "20_in_1hr", "score": 0.6},
    {"technique_id": "FZ-T010", "engine_name": "velocity_engine", "rule_name": "50_in_24hr", "score": 0.5},
    # FZ-T011 - Structuring
    {"technique_id": "FZ-T011", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.9},
    {"technique_id": "FZ-T011", "engine_name": "graph_analyzer", "rule_name": "degree_centrality", "score": 0.5},
    # FZ-T012 - Round Amount
    {"technique_id": "FZ-T012", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.9},
    # FZ-T013 - Micro-transaction
    {"technique_id": "FZ-T013", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.9},
    # FZ-T014 - Large Value Extraction
    {"technique_id": "FZ-T014", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.7},
    {"technique_id": "FZ-T014", "engine_name": "alert_service", "rule_name": "large_tx_threshold", "score": 0.9},
    # FZ-T020 - VPN/Proxy
    {"technique_id": "FZ-T020", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.9},
    # FZ-T021 - Off-Hours
    {"technique_id": "FZ-T021", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.7},
    {"technique_id": "FZ-T021", "engine_name": "behavioral_model", "rule_name": "elliptic_envelope", "score": 0.6},
    # FZ-T022 - Geographic Anomaly
    {"technique_id": "FZ-T022", "engine_name": "alert_service", "rule_name": "location_check", "score": 0.8},
    # FZ-T023 - Account Hopping
    {"technique_id": "FZ-T023", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.9},
    # FZ-T030 - Fraud Ring
    {"technique_id": "FZ-T030", "engine_name": "graph_analyzer", "rule_name": "connected_components", "score": 0.9},
    # FZ-T031 - Money Mule
    {"technique_id": "FZ-T031", "engine_name": "graph_analyzer", "rule_name": "betweenness_centrality", "score": 0.9},
    # FZ-T032 - Fan-Out
    {"technique_id": "FZ-T032", "engine_name": "graph_analyzer", "rule_name": "high_out_degree", "score": 0.9},
    # FZ-T033 - Layered Transactions
    {"technique_id": "FZ-T033", "engine_name": "case_analysis", "rule_name": "shared_nodes", "score": 0.8},
    # FZ-T034 - Flagged Neighbor
    {"technique_id": "FZ-T034", "engine_name": "graph_analyzer", "rule_name": "neighbor_degree", "score": 0.9},
    # FZ-T040 - Impersonation
    {"technique_id": "FZ-T040", "engine_name": "community_intel", "rule_name": "phone_match", "score": 1.0},
    # FZ-T041 - Phishing
    {"technique_id": "FZ-T041", "engine_name": "community_intel", "rule_name": "category_match", "score": 1.0},
    # FZ-T042 - Fake Loan
    {"technique_id": "FZ-T042", "engine_name": "community_intel", "rule_name": "loan_fraud_category", "score": 1.0},
    # FZ-T043 - Investment Scam
    {"technique_id": "FZ-T043", "engine_name": "community_intel", "rule_name": "investment_scam_category", "score": 0.9},
    {"technique_id": "FZ-T043", "engine_name": "case_analysis", "rule_name": "pattern_classification", "score": 0.7},
    # FZ-T050 - High-Risk Merchant
    {"technique_id": "FZ-T050", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.9},
    # FZ-T051 - Cross-Provider Arbitrage
    {"technique_id": "FZ-T051", "engine_name": "xgboost", "rule_name": "fraud_classifier", "score": 0.8},
    # FZ-T024 - Impossible Travel
    {"technique_id": "FZ-T024", "engine_name": "impossible_travel", "rule_name": "haversine_velocity", "score": 0.9},
    # FZ-T035 - Merchant Collusion
    {"technique_id": "FZ-T035", "engine_name": "merchant_collusion", "rule_name": "entity_link_analysis", "score": 0.8},
    {"technique_id": "FZ-T035", "engine_name": "merchant_collusion", "rule_name": "high_risk_category_volume", "score": 0.7},
    # FZ-T052 - Cash-Out Pattern
    {"technique_id": "FZ-T052", "engine_name": "cash_out_detector", "rule_name": "atm_withdrawal_after_inbound", "score": 0.85},
    {"technique_id": "FZ-T052", "engine_name": "cash_out_detector", "rule_name": "inbound_then_withdrawal", "score": 0.6},
    # FZ-T053 - Temporal Pattern
    {"technique_id": "FZ-T053", "engine_name": "temporal_detector", "rule_name": "same_amount_same_hour", "score": 0.75},
    {"technique_id": "FZ-T053", "engine_name": "temporal_detector", "rule_name": "regular_interval", "score": 0.8},
    {"technique_id": "FZ-T053", "engine_name": "temporal_detector", "rule_name": "temporal_cluster", "score": 0.65},
    # FZ-T054 - Agent Wallet Layering
    {"technique_id": "FZ-T054", "engine_name": "graph_analyzer", "rule_name": "agent_intermediate_hop", "score": 0.8},
    {"technique_id": "FZ-T054", "engine_name": "velocity_engine", "rule_name": "agent_wallet_volume", "score": 0.7},
    # FZ-T004 - SIM Swap
    {"technique_id": "FZ-T004", "engine_name": "sim_swap_detector", "rule_name": "device_ip_provider_churn", "score": 0.8},
    {"technique_id": "FZ-T004", "engine_name": "behavioral_model", "rule_name": "post_channel_change_takeover_pattern", "score": 0.6},
    # FZ-T055 - Bulk SIM Account Fabrication
    {"technique_id": "FZ-T055", "engine_name": "bulk_sim_fabrication", "rule_name": "shared_device_ip_cluster", "score": 0.8},
    {"technique_id": "FZ-T055", "engine_name": "entity_resolution", "rule_name": "shared_infrastructure_linkage", "score": 0.6},
    # FZ-T056 - USSD Channel Exploitation
    {"technique_id": "FZ-T056", "engine_name": "ussd_exploitation", "rule_name": "rapid_ussd_burst", "score": 0.75},
    {"technique_id": "FZ-T056", "engine_name": "velocity_engine", "rule_name": "ussd_script_pattern", "score": 0.5},
    # FZ-T057 - Cross-Border Mobile Money Abuse
    {"technique_id": "FZ-T057", "engine_name": "cross_border_abuse", "rule_name": "foreign_corridor_proxy", "score": 0.8},
    {"technique_id": "FZ-T057", "engine_name": "impossible_travel", "rule_name": "border_corridor_context", "score": 0.5},
]


async def seed():
    async with AsyncSessionLocal() as db:
        print("==> Seeding fraud tactics and techniques...")

        tactic_map = {}
        for tdata in TACTICS:
            tactic = await db.scalar(
                select(FraudTactic).where(FraudTactic.tactic_id == tdata["tactic_id"])
            )
            if tactic:
                tactic.name = tdata["name"]
                tactic.description = tdata["description"]
                tactic.order = tdata["order"]
            else:
                tactic = FraudTactic(
                    id=str(uuid.uuid4()),
                    tactic_id=tdata["tactic_id"],
                    name=tdata["name"],
                    description=tdata["description"],
                    order=tdata["order"],
                )
                db.add(tactic)
            tactic_map[tdata["tactic_id"]] = tactic
        await db.flush()

        tech_map = {}
        for tdata in TECHNIQUES:
            tactic = tactic_map[tdata["tactic_id"]]
            technique = await db.scalar(
                select(FraudTechnique).where(FraudTechnique.technique_id == tdata["technique_id"])
            )
            if not technique:
                technique = FraudTechnique(id=str(uuid.uuid4()), technique_id=tdata["technique_id"])
                db.add(technique)
            technique.tactic_id = tactic.id
            technique.name = tdata["name"]
            technique.description = tdata["description"]
            technique.status = TechniqueStatus(tdata["status"])
            technique.detection_methods = tdata["detection_methods"]
            technique.indicators = tdata["indicators"]
            technique.mitigations = tdata["mitigations"]
            technique.data_sources = tdata["data_sources"]
            tech_map[tdata["technique_id"]] = technique
        await db.flush()

        for ddata in DETECTIONS:
            technique = tech_map[ddata["technique_id"]]
            detection = await db.scalar(
                select(FraudTechniqueDetection).where(
                    FraudTechniqueDetection.technique_id == technique.id,
                    FraudTechniqueDetection.engine_name == ddata["engine_name"],
                    FraudTechniqueDetection.rule_name == ddata["rule_name"],
                )
            )
            if not detection:
                detection = FraudTechniqueDetection(
                    id=str(uuid.uuid4()),
                    technique_id=technique.id,
                    engine_name=ddata["engine_name"],
                    rule_name=ddata["rule_name"],
                )
                db.add(detection)
            detection.score = ddata["score"]

        await db.commit()
        print(f"==> Seeded/updated {len(TACTICS)} tactics and {len(TECHNIQUES)} techniques.")
        print(f"    Active: {sum(1 for t in TECHNIQUES if t['status'] == 'active')}")
        print(f"    Gaps: {sum(1 for t in TECHNIQUES if t['status'] == 'gap')}")


if __name__ == "__main__":
    asyncio.run(seed())
