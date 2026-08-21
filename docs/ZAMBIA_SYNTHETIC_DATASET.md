# FraudSense Zambia Synthetic Dataset v1

## What it is

This generator creates fictional Zambian mobile-money transactions for development, integration testing and shadow-policy experiments. Every row is marked `synthetic=1`. No real phone number, customer record, KYC record, complaint, provider fraud report or leaked dataset is used.

The dataset is structurally similar to PaySim, with compatible balance and account columns, but adds FraudSense fields such as provider, payment method, location, device, FZ-TXXX technique, scenario and provenance.

## Public basis

Scenario design is informed by these public sources:

- [Bank of Zambia Electronic Money Issuance Directives 2023](https://www.boz.zm/Directive202307ElectronicMoneyIssuance2023.pdf) — fraud monitoring, investigation, reporting and corrective-control expectations.
- [Bank of Zambia National Payment Systems Vision and Strategy 2023–2027](https://www.boz.zm/National_Payment_Systems_Vision_Strategy_2023_2027.pdf) — fraud prevention, cyber resilience, KYC and industry information sharing.
- [Bank of Zambia 2024 National Payment Systems report](https://www.boz.zm/2024NPSAnnualReport.pdf) — market and payment-system context.
- [ZICTA ICT statistics](https://www.zicta.zm/ict-statistics/report) — public communications-market context.
- [ZICTA 2022 National ICT Survey](https://www.zicta.zm/2022_report.pdf) — public survey evidence covering scam SMS/calls, financial loss and SIM swap experiences.
- [Zambia FIC 2024 Trends Report](https://fic.gov.zm/using-joomla/extensions/modules/user-modules/79-fic-news/124-trends-report-2024) — public cyber-fraud, reversal-scam, investment-scheme and laundering typologies.
- [GSMA Mobile Money Fraud Typologies and Mitigation Strategies](https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/gsma_resources/mobile-money-fraud-typologies-and-mitigation-strategies/) — public mobile-money fraud typologies.

The scenario weights and distributions are engineering assumptions. They are not estimates of Zambia's true fraud prevalence.

## Included scenarios

| Scenario | Technique | Synthetic behavior |
|---|---|---|
| Account takeover | FZ-T001 | New device, night activity, proxy/VPN and transfer to mule |
| Velocity breach | FZ-T010 | Closely timed transfers sharing a sender |
| Structuring | FZ-T011 | Repeated sub-threshold transfers to a mule |
| Micro probe | FZ-T013 | Sub-K5 test payments |
| Money mule ring | FZ-T031 | Repeated transfers around a mule pool |
| Impersonation | FZ-T040 | Victim-to-collector transfer |
| Fake loan fee | FZ-T042 | Repeated upfront-fee amounts |
| Investment collection | FZ-T043 | Many-to-one round-value collection |
| Cash-out | FZ-T052 | Mule-to-cash-out endpoint withdrawal |
| Agent wallet layering | FZ-T054 | Transfers through intermediate mule wallets |
| Reversal scam | FZ-T040 | Repeated social-engineering collection amounts |

## Realism and anti-shortcut controls

- At least 10% of legitimate transactions are **hard negatives**: night-time, VPN/proxy, round-value, large-value or new-device activity that remains legitimate.
- At least 20% of fraud is **subtle fraud**: daytime, ordinary-sized, non-VPN activity without a new-device giveaway.
- Activity follows daily peaks and pay-cycle/month-end seasonality rather than uniform timestamps.
- Fraud occurs in short campaigns with repeated entities and shared scenario IDs.
- Campaigns contain six events so the fifth event can exercise FraudSense's production 5-in-2-minute velocity rule.
- The default 300,000-row build uses roughly 55,000 fictional wallets, keeping ordinary graph degree low enough for mule and collector reuse to remain discriminative.
- Live scoring and offline holdout evaluation share sender-velocity, receiver fan-in and inbound-to-cash-out definitions.
- Baseline, seasonal and emerging time phases allow chronological robustness checks.
- Labels include a synthetic 7–44 day outcome delay and explicit provenance.
- Scenario, technique, outcome and generator-control fields are prohibited from model inputs and checked by the audit script.

Run the strict audit with:

```bash
python scripts/audit_zambia_synthetic.py \
  ../data/zambia_synthetic/zambia_synthetic_all.csv \
  --json-output ../data/zambia_synthetic/quality_report.json
```

## Generate it

From `backend/`:

```bash
python scripts/generate_zambia_synthetic.py \
  --rows 100000 \
  --fraud-rate 0.01 \
  --days 180 \
  --seed 260 \
  --output-dir ../data/zambia_synthetic
```

Outputs:

- `zambia_synthetic_all.csv`
- `zambia_synthetic_train.csv` — earliest 70%
- `zambia_synthetic_calibration.csv` — next 15%
- `zambia_synthetic_holdout.csv` — latest 15%
- `manifest.json` — seed, period, counts, scenarios and limitations

The same arguments and seed produce the same rows.

## Train FraudSense

The production trainer auto-detects this schema:

```bash
python scripts/train_models.py \
  --csv ../data/zambia_synthetic/zambia_synthetic_train.csv \
  --graph-csv ../data/zambia_synthetic/zambia_synthetic_train.csv \
  --calibration-csv ../data/zambia_synthetic/zambia_synthetic_calibration.csv \
  --dataset-type zambia_synthetic \
  --threshold-policy operational \
  --force
```

Always evaluate once on `zambia_synthetic_holdout.csv`. Do not tune a threshold against the holdout.

The Colab workflow reserves only 30 classifier alerts per 10,000 transactions. The remaining capacity in the 50-per-10,000 operational budget is reserved for sequence and graph detections. Its combined gate requires precision, alert-volume, subtle-fraud and per-scenario coverage simultaneously.

## Safety boundary

Good synthetic performance demonstrates that the software can recognize the patterns the generator encoded. It does not prove those patterns occur at the assumed rate in Zambia, nor that the model will achieve 70% precision on real traffic.

Therefore:

- Use the data for code completion, model plumbing, scenario coverage and demonstrations.
- Keep production auto-blocking disabled.
- Label all dashboards and model cards trained from this data as synthetic.
- Replace assumptions with authorized, representative outcome data when it becomes available.
