# FraudSense — AI Context

## Direction: Fraud TTP Matrix (ATT&CK-style)

FraudSense will build a structured fraud technique taxonomy modeled after MITRE ATT&CK, tailored to African mobile money fraud. This is in the design phase — guidelines pending.

### Detection Engines (existing)

| Engine | Weight | Algorithm | Detection |
|--------|--------|-----------|-----------|
| XGBoost | 45% | Supervised XGBoost | Learned fraud patterns from 50K labeled tx |
| Isolation Forest | 20% | Unsupervised outlier | Statistical anomalies |
| Behavioral Model | 15% | Elliptic Envelope | Account takeover (amount/time pattern deviation) |
| Velocity Engine | 10% | Redis sliding windows | 5 rules: 5/2min, 10/10min, 3 large/1hr, 20/1hr, 50/24hr |
| Graph Analyzer | 10% | NetworkX centrality | Fraud rings, money mules, central nodes |
| Community Intel | boost | Phone matching | Cross-ref against verified scam reports (6 categories) |
| Entity Resolution | — | SQL graph | Links accounts→devices→IPs→merchants |
| Impossible Travel | — | Haversine velocity | Geo-distance / time between successive tx |
| Cash-Out Detector | — | Inbound→ATM pattern | Mule cash-out behavior |
| Merchant Collusion | — | Entity link analysis | Merchant↔flagged entity connections |
| Temporal Detector | — | Periodicity matching | Same amount/hour, regular intervals |

---

## Fraud Technique Catalog (FZ-TXXX)

### Tactic: Identity & Account Manipulation (FZ-TA001)

| ID | Technique | Status | Detection |
|----|-----------|--------|-----------|
| FZ-T001 | Account Takeover (ATO) | ✅ Active | Behavioral Model, Anomaly Detector |
| FZ-T002 | Synthetic Identity | ✅ Active | XGBoost, Entity Resolution |
| FZ-T003 | Device Spoofing | ✅ Active | Entity Resolution (device→account links) |
| FZ-T004 | SIM Swap | 🔧 Gap | Needs provider API |
| FZ-T005 | New Account Fraud | ✅ Active | XGBoost, Behavioral Model (first tx) |

### Tactic: Transaction Abuse (FZ-TA002)

| ID | Technique | Status | Detection |
|----|-----------|--------|-----------|
| FZ-T010 | Velocity Breach | ✅ Active | Velocity Engine (5 rules) |
| FZ-T011 | Structuring / Smurfing | ✅ Active | XGBoost, Graph Analyzer |
| FZ-T012 | Round Amount Laundering | ✅ Active | XGBoost (amount % 100 == 0) |
| FZ-T013 | Micro-transaction Probe | ✅ Active | XGBoost (< 5 ZMW) |
| FZ-T014 | Large Value Extraction | ✅ Active | XGBoost, Alert Service (> 10K ZMW) |

### Tactic: Obfuscation (FZ-TA003)

| ID | Technique | Status | Detection |
|----|-----------|--------|-----------|
| FZ-T020 | VPN / Proxy Routing | ✅ Active | XGBoost (is_vpn, is_proxy flags) |
| FZ-T021 | Off-Hours Operation | ✅ Active | XGBoost, Behavioral Model (23:00–05:00) |
| FZ-T022 | Geographic Anomaly | ✅ Active | Alert Service (unusual location) |
| FZ-T023 | Account Hopping | ✅ Active | XGBoost (same_prefix sender/receiver) |
| FZ-T024 | Impossible Travel | ✅ Active | Impossible Travel Detector (haversine velocity) |

### Tactic: Collusion & Networks (FZ-TA004)

| ID | Technique | Status | Detection |
|----|-----------|--------|-----------|
| FZ-T030 | Fraud Ring Detection | ✅ Active | Graph Analyzer (connected components) |
| FZ-T031 | Money Mule Network | ✅ Active | Graph Analyzer (betweenness centrality) |
| FZ-T032 | Fan-Out Collection | ✅ Active | Graph Analyzer (high out-degree) |
| FZ-T033 | Layered Transactions | ✅ Active | Case Analysis (shared sender/receiver nodes) |
| FZ-T034 | Flagged Neighbor Proximity | ✅ Active | Graph Analyzer (≥3 high-degree neighbors) |
| FZ-T035 | Merchant Collusion | ✅ Active | Merchant Collusion Detector (entity link analysis, volume) |

### Tactic: Social Engineering (FZ-TA005)

| ID | Technique | Status | Detection |
|----|-----------|--------|-----------|
| FZ-T040 | Impersonation Scam | ✅ Active | Community Intel (phone match) |
| FZ-T041 | Phishing Campaign | ✅ Active | Community Intel (category match) |
| FZ-T042 | Fake Loan Scam | ✅ Active | Community Intel (loan_fraud category) |
| FZ-T043 | Investment / Ponzi Scheme | ✅ Active | Community Intel + Case Analysis |

### Tactic: Platform Abuse (FZ-TA006)

| ID | Technique | Status | Detection |
|----|-----------|--------|-----------|
| FZ-T050 | High-Risk Merchant Abuse | ✅ Active | XGBoost (betting/crypto merchants) |
| FZ-T051 | Cross-Provider Arbitrage | ✅ Active | XGBoost (z-score deviation) |
| FZ-T052 | Cash-Out Pattern | ✅ Active | Cash-Out Detector (inbound→ATM withdrawal pattern) |
| FZ-T053 | Temporal Pattern Matching | ✅ Active | Temporal Detector (same amount/hour, regular intervals) |
| FZ-T054 | Agent Wallet Layering | ✅ Active | Graph Analyzer, Velocity Engine (intermediate hop, volume) |
| FZ-T055 | Bulk SIM Account Fabrication | 🔧 Gap | No detection — needs provider API / SIM registration data |
| FZ-T056 | USSD Channel Exploitation | 🔧 Gap | No detection — needs carrier API / USSD session logs |
| FZ-T057 | Cross-Border Mobile Money Abuse | 🔧 Gap | No detection — needs provider API / cross-border tx data |

---

## Build Status

### Phase 1: Technique Registry (data layer) ✅ DONE
- [x] `backend/app/models/technique.py` — FraudTactic, FraudTechnique, FraudTechniqueDetection models
- [x] `backend/app/models/alert.py` — added technique_id FK
- [x] `backend/migrations/versions/0006_fraud_technique_registry.py` — 3 new tables + column
- [x] `backend/scripts/seed_techniques.py` — seeds 6 tactics + 33 techniques + 46 detection rules
- [x] `backend/scripts/entrypoint.sh` — runs seed on startup
- [x] `backend/app/models/__init__.py` — exports new models

### Phase 2: Detection Mapping (backend) ✅ DONE
- [x] `backend/app/ml/technique_mapping.py` — central registry: AlertType→FZ-TXXX, case patterns, velocity rules, graph signals, community categories
- [x] `backend/app/services/alert_service.py` — assigns technique_id on alert creation
- [x] `backend/app/services/case_analysis.py` — returns technique_id + technique_ids in analysis output
- [x] `backend/app/api/v1/research.py` — 3 endpoints:
  - `GET /api/v1/research/matrix` — tactics × techniques grid
  - `GET /api/v1/research/techniques/{id}` — detail + stats + recent alerts
  - `GET /api/v1/research/tactics` — tactic overviews with counts

### Phase 3: Frontend Research Dashboard ✅ DONE
- [x] `frontend/src/types/index.ts` — research types (Tactic, Technique, FraudMatrix, etc.)
- [x] `frontend/src/services/clients.ts` — createResearchApi with matrix/tactics/technique
- [x] `frontend/src/services/api.ts` — researchApi export
- [x] `frontend/src/pages/Research.tsx` — fraud TTP matrix grid with:
  - Color-coded technique cards (active/gap/available)
  - Tactic tab navigation
  - Stats bar (techniques, active, gaps, alerts)
  - Click → technique detail page (detection engines, indicators, mitigations, data sources, recent alerts)
- [x] `frontend/src/App.tsx` — public `/research` route
- [x] `frontend/src/pages/Community.tsx` — links to research matrix in tools + footer

### Phase 4: Gap Techniques (detection engines) ✅ DONE (4/5 implemented, 4 new techniques added)
- [x] **FZ-T024 - Impossible Travel** — `app/ml/impossible_travel.py` haversine velocity check
- [x] **FZ-T035 - Merchant Collusion** — `app/ml/merchant_collusion.py` entity link analysis + volume
- [x] **FZ-T052 - Cash-Out Pattern** — `app/ml/cash_out_detector.py` inbound→ATM withdrawal detection
- [x] **FZ-T053 - Temporal Pattern Matching** — `app/ml/temporal_detector.py` same amount/hour, regular intervals, temporal clusters
- [x] **FZ-T054 - Agent Wallet Layering** — added to registry (graph_analyzer, velocity_engine detection)
- [x] **FZ-T055 - Bulk SIM Account Fabrication** — added to registry (gap — needs SIM reg data)
- [x] **FZ-T056 - USSD Channel Exploitation** — added to registry (gap — needs carrier API)
- [x] **FZ-T057 - Cross-Border Mobile Money Abuse** — added to registry (gap — needs provider API)
- [ ] **FZ-T004 - SIM Swap Detection** — Needs provider API integration

### Phase 5: Paid Operations Dashboard (not started)
- [ ] Operations `/operations` route — paid tier
- [ ] Real-time transaction scoring feed
- [ ] Case management with technique tagging
- [ ] Entity graph visualization (accounts, devices, IPs linked)
- [ ] Custom rule builder per technique
- [ ] Alert triage mapped to FZ-TXXX techniques

### Phase 6: Monetization ✅ DONE (ZMW-only, realistic pricing)
- [x] API key tiers (free / starter / business / enterprise) — schema exists, wire up
- [x] ZMW-only pricing (K 0 / K 199 / K 990 / Custom) — USD removed from API/schemas/frontend
- [x] Subscription plans API + tenant subscription tracking
- [x] Checkout session placeholder (Stripe stub)
- [x] Billing portal placeholder
- [x] Tier enforcement in community API key system
- [ ] Stripe real integration — payments, webhooks, invoices
- [ ] Public API access for technique lookup (free tier)
- [ ] Transaction scoring API (paid tier, pay-per-call)
- [ ] Case management SaaS (monthly seat)
- [ ] Entity intelligence subscription
- [ ] Custom threat intel feed (retainer)
- [ ] Usage metering background job + 429 enforcement

### Phase 7: Browser Extension ✅ DONE (store-ready + site download)
- [x] `frontend/extension/` — Chrome Manifest V3 extension (v1.1.0)
- [x] Right-click context menu → lookup phone number
- [x] Popup UI: phone lookup, scam report, clipboard paste
- [x] Content script: auto-detect phone numbers on pages, hover tooltip with risk score
- [x] API key management in extension settings
- [x] Quick action: paste from clipboard, report scam link
- [x] Store-ready manifest (short_name, key, updated description)
- [x] Configurable API base (dev localhost + production)
- [x] `frontend/public/extension.zip` — downloadable from site
- [x] Download link on all community pages (Community, Lookup, Report, API pages)
- [x] `frontend/extension/build.sh` — packaging script for distribution

### Phase 8: UI-Based Model Training ✅ DONE (sample data generator)
- [x] `backend/app/models/training.py` — TrainingBatch + TrainingSample models
- [x] `backend/app/api/v1/training.py` — CSV/TSV upload, column mapping, validation, retrain trigger
- [x] `backend/app/api/v1/training.py` — `GET /api/v1/training/sample` generates 200 realistic Zambian mobile money transactions
- [x] `frontend/src/pages/Training.tsx` — Drag-and-drop CSV upload, preview, column mapping, batch history
- [x] `frontend/src/pages/Training.tsx` — "Download Sample CSV" button with realistic sample data
- [x] `train_models.py` updated to also read from `training_samples` table
- [x] Migration `0008_training_data.py`
- [ ] FZ-T004 SIM Swap detection (needs provider API)
- [x] FZ-T024 Impossible Travel detection — `app/ml/impossible_travel.py`
- [x] FZ-T035 Merchant Collusion detection — `app/ml/merchant_collusion.py`
- [x] FZ-T052 Cash-Out Pattern detection — `app/ml/cash_out_detector.py`
- [x] FZ-T053 Temporal Pattern Matching detection — `app/ml/temporal_detector.py`

---

### Phase 9: Production ML Pipeline — MLOps Infrastructure ✅ DONE
- [x] `backend/app/ml/drift_detector.py` — Data drift monitoring (feature distribution shift, PSI, fraud rate drift)
- [x] `backend/app/ml/ab_testing.py` — A/B testing for model rollout (traffic splitting, auto-promote/rollback)
- [x] `backend/app/ml/model_versioning.py` — Git LFS integration, version snapshots, rollback support
- [x] `colab/FraudSense_Production_Training.ipynb` — End-to-end notebook: loads 4 Kaggle datasets, trains all 9 models, generates metrics + drift baseline + A/B config
- [x] `colab/FraudSense_PaySim_Colab_Training_v3.ipynb` — PaySim dataset (`PS_20174392719_1491204439457_log.csv`) training from Google Drive: ABI-safe pinned setup with one-time runtime restart, chronological train/calibration/holdout windows, broader graph sample, production-compatible artifacts, bundle validation, and zip export to Drive
- [x] `colab/FraudSense_PaySim_Operational_Training_v4.ipynb` — operational successor to v3; adds an alert-budget threshold policy (maximum 50 alerts per 10K, preferred precision at least 10%) while retaining v3 as a reference
- [x] `train_models.py` cleanup fixed — canonical pkls (fraud_classifier/anomaly_detector/anomaly_scaler/behavioral_model) + ensemble sub-models (random_forest/lightgbm_classifier/neural_network) are no longer deleted after training
- [x] API endpoints: `GET /api/v1/models/drift/status`, `POST /api/v1/models/drift/check`, `GET /api/v1/models/ab-testing/status`, `POST /api/v1/models/ab-testing/set-challenger`, `POST /api/v1/models/ab-testing/evaluate`, `GET /api/v1/models/versions`
- [x] Retrain pipeline now creates model snapshots before overwriting (`snapshot_current_models`)
- [x] Health endpoint reports drift readiness and A/B testing status
- [x] A/B testing integrated into scoring pipeline (transaction_id hash bucketing)
- [x] Auto-promote/rollback runs on periodic model check (every 30s)

## Architecture

`backend/app/ml/` — 9 engines + 4 gap detectors + drift/ab/versioning, `backend/app/services/` — orchestration & case analysis, `frontend/` — React/TS dashboard. Full inventory in docs.

### Notes
- Case analysis already classifies patterns (case_analysis.py:17-28)
- Alert types map to techniques (alert.py:17-26)
- Velocity rules in config.py:53
- Technique IDs follow format: FZ-TXXX (FZ = FraudSense Zambia, T = Technique, XXX = number)
- Tactic IDs follow format: FZ-TAXXX (TA = Tactic)

### Running
- **Backend**: `ML_MODELS_PATH=/tmp/opencode/ml_models .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8001` in `backend/`
- **Frontend**: `python3 spa_server.py dist/ 3000` in project root
- **Default admin**: admin@fraudsense.com / admin123
- **Default analyst**: analyst@fraudsense.com / analyst123
- Seeded data auto-populates on fresh DB (checks tx count > 50 before seeding)
- Docker uvicorn on port 8000 (root), dev instance on 8001 (user)
- bcrypt pinned to <5 for passlib 1.7.4 compat
- ML_MODELS_PATH must point to a writable dir with feature_stats.json; `/tmp/opencode/ml_models` has the file
