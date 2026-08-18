# FraudSense Data and 70% Confidence Plan

Last reviewed: 18 August 2026

## Purpose

This is the reminder and acquisition checklist for moving FraudSense from a PaySim-trained demonstration into an automated fraud-decision system.

"70% confidence" must not mean that a raw model score happens to be 0.70. For deployment, use these definitions:

- **70% precision:** at least 70 of every 100 high-confidence alerts are confirmed fraud.
- **Calibrated probability:** transactions assigned approximately 0.70 probability should prove fraudulent approximately 70% of the time.
- **Recall is reported separately:** precision can be increased by flagging almost nothing, so every result must also state recall, alert volume, false-positive cost and sample size.

Current PaySim holdout baseline: 151 alerts, 6 true frauds, 145 false positives and 26 missed frauds. Precision is about 4% and recall is 18.75%. It is suitable for shadow testing and manual review, not automatic blocking.

## Today's operating constraint: public data only

Until an authorized data-sharing agreement is in place, FraudSense will use only public, lawfully accessible data:

- The existing public PaySim synthetic transaction dataset for pipeline development and repeatable tests.
- Public aggregate reports from BoZ, ZICTA and GSMA for market context, technique coverage and monitoring assumptions.
- Public API sandbox-generated transactions from MTN or Airtel, subject to their developer terms.
- Public scam reports only when their terms permit reuse; store provenance and do not treat an unverified allegation as confirmed fraud.

Do not ingest customer ledgers, KYC records, phone subscriber data, SIM-swap history, private complaints, chargebacks, provider fraud reports or leaked/scraped personal data today. Do not attempt to identify people by joining public datasets.

Public/synthetic data can make the software operational and test its automation, but it cannot establish production precision on real Zambian transactions. While this constraint applies, all decisions remain simulation, shadow scoring or manual-review recommendations. Automatic blocking remains disabled.

## Where the required information comes from

| Information | Best source | How to obtain it | Notes |
|---|---|---|---|
| Transaction events and final status | FraudSense customers' payment ledger, switch, processor or mobile-money integration | Read-only event stream, webhooks or daily encrypted export | Required for both training and live scoring. Provider developer APIs expose payment initiation/status, but usually not confirmed-fraud labels. |
| Confirmed fraud outcomes | Chargebacks, reversals, customer complaints, investigation decisions and provider fraud operations | Create a signed data-sharing agreement and a standardized outcome export | This is the most important source of labels. Preserve event time and label time to avoid training leakage. |
| Legitimate outcomes | Mature transactions with no dispute after an agreed observation window | Generate labels only after the window closes | "Not yet reported" is not automatically legitimate. Use `unknown` until maturity. |
| Analyst decisions | FraudSense case-management workflow | Require reason, evidence, reviewer, timestamp and technique ID on closure | Analyst suspicion is a weaker label than a chargeback/provider-confirmed outcome. |
| Account and KYC history | Participating bank, wallet provider or merchant | Contracted, purpose-limited fields or derived risk indicators | Prefer pseudonymous IDs and indicators over raw NRC/passport images. |
| Device, IP and session signals | Customer app/backend, device-risk service and provider | SDK/server telemetry with notice, lawful basis and retention limits | Needed for device sharing, proxy/VPN, ATO and impossible-travel features. |
| SIM-swap and subscriber tenure | Mobile network operator | Commercial operator partnership/API; request derived flags such as `sim_swap_age_hours` | Not generally supplied by collection/disbursement APIs. Required to close FZ-T004 properly. |
| Merchant outcomes | Merchant acquirer/aggregator, complaints and settlement system | Merchant agreement plus periodic risk/outcome feed | Needed for collusion, refund abuse and high-risk merchant models. |
| Entity links | Internal account/device/IP/phone/merchant identifiers | Build pseudonymous link tables from authorized feeds | Powers graph/ring/mule detection. Never scrape private identity data. |
| Scam intelligence | Verified community reports, provider notices and law-enforcement disclosures | Verification workflow and lawful sharing agreements | Keep provenance and confidence; unverified reports must not become ground truth. |
| Population/context statistics | BoZ, ZICTA and GSMA publications | Download reports and record publication/version | Useful for threat modelling and monitoring, not transaction-level training labels. |

## Provider and authority starting points

### Mobile-money integrations

- [MTN MoMo API](https://momo.mtn.com/api/) — collections, disbursements, transaction status and account balance. Register a sandbox application, then contact MTN for Zambia production onboarding and a fraud/SIM-swap data partnership.
- [MTN Payments V1](https://dev.developers.mtn.com/products/payments-v1) — the official product page lists Zambia and provides payment schemas and a Swagger definition.
- [MTN Zambia collections operating procedures](https://momoapi.mtn.com/Zambia_Widget_productDetails) — Zambia-specific partner and transaction information.
- [Airtel Africa developer portal](https://developers.airtel.africa/developer) — register an application for collections/disbursements and request Zambia production onboarding. Ask Airtel separately for fraud outcomes, disputes and SIM/account risk indicators.

For each provider, request a named commercial contact and ask for:

- Sandbox and production API access.
- Webhooks with immutable transaction IDs and final status.
- Historical transaction export for an agreed period.
- Confirmed fraud, dispute, reversal and recovery outcomes.
- Pseudonymous sender/receiver, merchant, device and agent identifiers.
- SIM-swap age, account age, KYC tier and channel risk as derived indicators.
- Data dictionary, event-time semantics, retention rules and service-level expectations.

### Regulation, compliance and market context

- [Bank of Zambia 2024 National Payment Systems report](https://www.boz.zm/2024NPSAnnualReport.pdf) — market structure and designated payment providers for partnership outreach.
- [BoZ Electronic Money Issuance Directives 2023](https://www.boz.zm/Directive202307ElectronicMoneyIssuance2023.pdf) — requires effective fraud detection, monitoring, investigation and reporting, customer-data protection and corrective controls.
- [BoZ National Payment Systems Vision and Strategy 2023–2027](https://www.boz.zm/National_Payment_Systems_Vision_Strategy_2023_2027.pdf) — describes fraud monitoring, cyber resilience, information sharing and KYC direction.
- [ZICTA ICT statistics](https://www.zicta.zm/ict-statistics/report) — operator and national ICT adoption context.
- [Zambia Data Protection Act No. 3 of 2021](https://www.dataprotection.gov.zm/download/act-no-3-the-data-protection-act-2021_0/) and [DPC registration portal](https://registration.dataprotection.gov.zm/) — confirm controller/processor registration, lawful basis, security, retention, breach and cross-border requirements before ingesting personal data.
- [Financial Intelligence Centre reporting guidance](https://www.fic.gov.zm/reporting) — determine whether the operating entity is a reporting entity and establish its STR process. STR information must be handled under applicable confidentiality rules and must not be treated as a casual model-training feed.
- [GSMA mobile-money fraud typologies](https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/gsma_resources/mobile-money-fraud-typologies-and-mitigation-strategies/) — technique coverage and mitigations for threat modelling; it is not a labelled transaction dataset.

Obtain written advice from Zambian legal/compliance professionals before production processing. This checklist is engineering guidance, not legal advice.

## Minimum transaction and outcome contract

Each record should provide the following where lawfully available:

```text
transaction_id, event_time_utc, final_status, amount, currency,
transaction_type, channel, provider, merchant_category,
sender_entity_id_hash, receiver_entity_id_hash, merchant_id_hash,
device_id_hash, ip_prefix_or_risk, location_region,
account_age_days, kyc_tier, sim_swap_age_hours,
sender_velocity_2m, sender_velocity_1h, receiver_velocity_1h,
is_reversal, is_chargeback, outcome_label, outcome_source,
outcome_time_utc, label_confidence, investigation_id
```

Rules:

- Hash/tokenize stable identifiers before delivery where possible.
- Keep the tokenization key outside the ML environment.
- Store raw personal data only when necessary and authorized.
- Use `fraud`, `legitimate` and `unknown`; never force unresolved cases into `legitimate`.
- Record whether a fraud label is customer-reported, analyst-suspected, provider-confirmed, chargeback-confirmed or law-enforcement-confirmed.
- Split training/calibration/holdout chronologically and by outcome availability.

## Automation design

1. Ingest events into an immutable transaction stream.
2. Score using the classifier plus velocity, graph, behavioral, device, community and provider signals.
3. Calibrate probabilities on a recent, untouched calibration window.
4. Route decisions:
   - **High:** only a validated threshold meeting the precision gate; initially hold/step-up rather than irreversible blocking.
   - **Medium:** analyst review or customer/provider verification.
   - **Low:** allow, log and continue monitoring.
5. Join delayed disputes, chargebacks and investigation outcomes back to the original transaction.
6. Recompute precision, recall, false-positive rate, alert rate, prevented loss and customer impact daily.
7. Retrain on a schedule only after data-quality checks; deploy as a challenger in shadow mode.
8. Promote only after passing gates; automatically roll back on drift, data-contract failure or performance deterioration.

## Deployment gates

Automatic high-confidence action remains disabled until all are true:

- [ ] Legal basis, provider/customer contracts, DPC obligations and retention policy are documented.
- [ ] Production data contract and label definitions are signed off.
- [ ] At least one representative chronological holdout window is completely untouched during training and threshold selection.
- [ ] High-confidence precision is at least 70% on that holdout.
- [ ] Precision is accompanied by sample count and a confidence interval; the result is not based on only a handful of fraud cases.
- [ ] A business-approved minimum recall and maximum alert rate are also met.
- [ ] Cost analysis covers false blocks, missed fraud, reviews and recoveries.
- [ ] Shadow operation remains stable through the agreed observation period.
- [ ] Human override, audit trail, appeal/recovery and emergency kill switch work.
- [ ] Drift, missing-field and provider-outage behavior has been tested.
- [ ] Rollback has been exercised successfully.

If no threshold passes, FraudSense must abstain and route cases to review. It must never relabel a lower-quality threshold as "70% confident."

## Acquisition tracker

| Task | Owner | Target date | Status/evidence |
|---|---|---|---|
| Name the first pilot bank, PSP, aggregator or merchant |  |  |  |
| Contact MTN Zambia commercial/API team |  |  |  |
| Contact Airtel Money Zambia commercial/API team |  |  |  |
| Appoint legal/compliance and data-protection owners |  |  |  |
| Confirm DPC registration/controller-processor roles |  |  |  |
| Sign pilot data-processing/data-sharing agreement |  |  |  |
| Approve transaction and outcome data dictionary |  |  |  |
| Receive a pseudonymized historical sample |  |  |  |
| Profile missingness, duplicates, leakage and label delay |  |  |  |
| Configure live event/webhook feed |  |  |  |
| Configure dispute/chargeback/outcome feedback feed |  |  |  |
| Run shadow evaluation and publish model card |  |  |  |
| Approve high/medium/low action policy |  |  |  |
| Exercise rollback and incident response |  |  |  |

## What to bring to the next FraudSense session

- The intended first customer/provider and a contact person.
- A redacted API data dictionary or sample of 100–1,000 rows.
- Definitions for confirmed fraud, legitimate and unresolved outcomes.
- Typical dispute/chargeback delay.
- Expected daily transaction volume and acceptable review capacity.
- Business cost of one false block versus one missed fraud.
- Compliance constraints on storage location, retention and personal identifiers.
- Whether high-confidence action should hold, step up authentication, delay, reject or only alert.
