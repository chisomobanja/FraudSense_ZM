# FraudSense_ZM — Complete Repository Summary

## What This Repo Is

FraudSense_ZM is a **production-grade AI fraud detection platform** purpose-built for **African mobile money / financial markets** (Zambia first). It detects fraud across mobile money transactions, community-scam intelligence, and entity-linked fraud networks — using a weighted ensemble of ML models applied to every transaction in near-real-time.

It is structured like a **SaaS startup codebase**: a FastAPI Python backend serving a React/TypeScript dashboard, with browser extension, subscription billing, and a MITRE ATT&CK-style fraud technique taxonomy (33 techniques across 6 tactics).

---

## What We HAVE (built and working)

### Detection Engines (9 ML/DL engines + 4 gap detectors)

- **XGBoost Classifier** (35% weight) — Supervised binary classifier, 300 trees, ~19 features, trained on labeled transactions
- **Isolation Forest** (15%) — Unsupervised outlier detection (200 estimators, 5% contamination)
- **Behavioral Model** (10%) — Elliptic Envelope, detects account takeover via amount/time pattern deviation
- **Velocity Engine** (10%) — Redis sliding windows enforcing 5 rules (5tx/2min, 10/10min, 3 large/1hr, 20/1hr, 50/24hr)
- **Graph Analyzer** (10%) — NetworkX degree/betweenness centrality for fraud rings and money mules
- **Enhanced Classifier** — Ensemble of Random Forest + XGBoost + LightGBM + Neural Network
- **Autoencoder Detector** — Neural network reconstruction-loss anomaly detection
- **Advanced Graph Analyzer** — Louvain/Leiden community detection + Node2Vec entity similarity
- **Knowledge Graph** — In-memory entity relationship graph for path finding

**Gap Detectors** (applied as score boosts):
- **Impossible Travel** (FZ-T024) — Haversine distance/time velocity
- **Cash-Out Pattern** (FZ-T052) — Inbound→ATM withdrawal detection
- **Merchant Collusion** (FZ-T035) — Entity link analysis + volume anomalies
- **Temporal Pattern** (FZ-T053) — Periodicity matching (same amount/hour, regular intervals)

### Backend Architecture

- **Framework**: FastAPI (Python 3.11, async, uvicorn)
- **Database**: PostgreSQL 15 (SQLAlchemy async ORM, Alembic migrations)
- **Cache**: Redis 7 (velocity engine, session cache)
- **Auth**: JWT (HS256) + bcrypt (12 rounds) + RBAC (super_admin/admin/analyst/viewer/client)
- **API Rate Limiting**: slowapi (60 req/min default)

### Database — 10 Alembic Migrations

| Migration | Tables Added |
|-----------|-------------|
| 0001 | Users, Tenants, Transactions, Alerts, Cases, CaseNotes, Entities, EntityRelationships, AuditLogs |
| 0002 | ScamReports, BusinessApiKeys |
| 0003 | Community review fields |
| 0004 | ScreenshotSamples (OCR pipeline) |
| 0005 | OSINT investigations |
| 0006 | FraudTactic, FraudTechnique, FraudTechniqueDetection + technique_id FK on alerts |
| 0007 | SubscriptionPlan, TenantSubscription (billing) |
| 0008 | TrainingBatch, TrainingSample (UI-based training) |
| 0009 | Extended entity types |
| 0010 | LeadInvestigation, LeadFinding (replaces old OSINT tables) |

### Complete API Surface (~55 endpoints)

- **Auth**: login, profile
- **Transactions**: score single, score batch, list, detail
- **Alerts**: list, detail, resolve, stats summary
- **Cases**: CRUD, notes, analysis (technique tagging), stats
- **Dashboard**: overview KPIs, fraud trend, risk distribution, top merchants, recent activity
- **Entities**: list, detail, network graph (depth param), relationships
- **ML Models**: performance metrics, feature importance, retrain, version history, rollback
- **Users**: CRUD (admin only)
- **Community**: stats (public), reports (list/submit/upload/upvote), phone lookup (tier-limited), moderation, API key management
- **Screenshots**: upload (with OCR), review queue, annotate, reject, stats
- **Research (Fraud TTP Matrix)**: tactics×techniques grid, tactic overviews, technique detail+stats+alerts (public)
- **Billing**: plans, subscription, checkout session (stub), portal (stub), cancel, admin list, stripe webhook (stub)
- **Training**: sample CSV download, upload CSV/TSV, confirm mapping, batches overview/detail
- **Intelligence**: knowledge graph stats, entity networks, path finding, communities, fraud rings, similar entities, OSINT enrichment, campaigns, leads
- **Leads**: investigate domain/company/phone/email/person, list investigations, detail
- **WebSocket**: real-time live transaction feed (`/ws/transactions/live`)
- **Health**: health check + model status

All endpoints under `/api/v1/`.

### Frontend — 20 Pages (React/TypeScript, Vite, Tailwind CSS)

| Route | Page | Access |
|-------|------|--------|
| `/login` | Login | Public |
| `/community` | Community DB landing | Public |
| `/community/lookup` | Phone lookup | Public |
| `/community/report` | Scam report submission | Public |
| `/community/api` | API key management | Public |
| `/` | Dashboard (KPIs) | JWT |
| `/transactions` | Transaction list | JWT |
| `/alerts` | Alert management | JWT |
| `/cases` | Case management | JWT |
| `/entities` | Entity intelligence | JWT |
| `/models` | ML model management | Admin |
| `/users` | User admin | Admin |
| `/screenshots` | OCR pipeline | JWT |
| `/community-ops` | Community moderation | Analyst+ |
| `/billing` | Subscription management | JWT |
| `/training` | CSV upload + model training | JWT |
| `/intelligence` | Knowledge graph + OSINT | JWT |
| `/campaigns` | Scam campaign detection | JWT |
| `/leads` | Investigation leads | JWT |
| `/research` | Fraud TTP Matrix | Public |

### Browser Extension (Chrome Manifest V3, v1.1.0)

- Right-click context menu → lookup phone number
- Right-click context menu → report phone as scam
- Popup UI: phone lookup, scam report, clipboard paste
- Content script: auto-detect phone numbers on pages, hover tooltip with risk score
- API key management in extension settings
- Configurable API base (localhost for dev, fraudsense.zm for prod)
- Downloadable `extension.zip` from site

### Fraud Technique Catalog — 33 Techniques across 6 Tactics

| Tactic ID | Tactic Name | Techniques |
|-----------|-------------|-----------|
| FZ-TA001 | Identity & Account Manipulation | FZ-T001 (ATO), T002 (Synthetic ID), T003 (Device Spoof), T004 (SIM Swap — **GAP**), T005 (New Account) |
| FZ-TA002 | Transaction Abuse | FZ-T010 (Velocity), T011 (Structuring), T012 (Round Amount), T013 (Micro-tx), T014 (Large Value) |
| FZ-TA003 | Obfuscation | FZ-T020 (VPN/Proxy), T021 (Off-Hours), T022 (Geo Anomaly), T023 (Account Hopping), T024 (Impossible Travel) |
| FZ-TA004 | Collusion & Networks | FZ-T030 (Fraud Ring), T031 (Money Mule), T032 (Fan-Out), T033 (Layered), T034 (Flagged Neighbor), T035 (Merchant Collusion), T054 (Agent Wallet Layering) |
| FZ-TA005 | Social Engineering | FZ-T040 (Impersonation), T041 (Phishing), T042 (Fake Loan), T043 (Ponzi) |
| FZ-TA006 | Platform Abuse | FZ-T050 (High-Risk Merchant), T051 (Cross-Provider Arbitrage), T052 (Cash-Out Pattern), T053 (Temporal Pattern), T055 (Bulk SIM — **GAP**), T056 (USSD Exploit — **GAP**), T057 (Cross-Border — **GAP**) |

**Status**: 30 techniques ACTIVE (detection built), 4 marked as GAPS (no detection — need external data/API).

### Monetization / Billing

ZMW-only pricing:

| Tier | Price | Daily Lookups | Monthly Scoring |
|------|-------|---------------|-----------------|
| Free | K 0 | 100 | 100 |
| Starter | K 199 | 10,000 | 5,000 |
| Business | K 990 | 100,000 | 100,000 |
| Enterprise | Custom | 10M | 10M |

Stripe integration is **not yet wired** — checkout/portal/webhook endpoints exist as stubs with placeholder responses only.

### Scoring Formula

```
final_score = classifier(0.35) + anomaly(0.15) + velocity(0.10) + behavioral(0.10)
            + graph(0.10) + autoencoder(0.10) + advanced_graph(0.10)
            + community_boost + gap_boosts
```

Risk thresholds: CRITICAL >= 0.85, HIGH >= 0.75, MEDIUM >= 0.45, LOW < 0.45.

### Infrastructure / DevOps

- **Docker Compose**: 6 services — PostgreSQL 15, Redis 7, Neo4j 5, FastAPI backend (port 8000), React/Nginx frontend (port 3000), Nginx reverse proxy
- **Dockerfiles**: Python 3.11 slim for backend, Node build + Nginx for frontend
- **CI/CD**: GitHub Actions (deploy-backend.yml, deploy-frontend.yml, main_branch.yml)
- **Load Testing**: Locust script in `backend/tests/load/locustfile.py`
- **Unit Tests**: 6 files covering entity resolution, feature engineering, fraud classifier, graph analyzer, scoring engine, velocity engine
- **Integration Tests**: auth and community endpoint tests

### Docs & Design Assets

- `docs/` — 7 files covering architecture, backend, frontend, data/API, code atlas, dependency map, module inventory
- `design/` — 4 files covering public sitemap, internal IA, design system, page wireframes
- `colab/` — Google Colab notebook for model training
- `Datasets/` — Raw CSV datasets for training (AIML, SAML-D, financial scams, etc.)

---

## What We INTEND to Have (not started / partially started)

### Phase 5 — Paid Operations Dashboard (not started)
- Real-time transaction scoring feed
- Case management with technique tagging
- Entity graph visualization (accounts, devices, IPs linked)
- Custom rule builder per technique
- Alert triage mapped to FZ-TXXX techniques

### Phase 6 — Monetization Gaps (partially stubbed)
- **Stripe real integration** — payments, webhooks, invoices (endpoints exist as stubs)
- Public API access for technique lookup (free tier)
- Transaction scoring API (paid tier, pay-per-call)
- Case management SaaS (monthly seat)
- Entity intelligence subscription
- Custom threat intel feed (retainer)
- Usage metering background job + 429 rate-limit enforcement

### Phase 8 — UI-Based Training (mostly done, missing retrain wiring)
- `train_models.py` updated to read from `training_samples` table but needs verification

### Phase 9 — Production ML Pipeline / MLOps Infrastructure ✅ DONE
- **Data Drift Detector** (`backend/app/ml/drift_detector.py`) — Per-feature distribution shift (z-score), Population Stability Index (PSI), fraud rate drift, missing feature ratio. Runs periodic checks and emits retrain recommendations
- **A/B Testing Module** (`backend/app/ml/ab_testing.py`) — Routes live traffic by transaction_id hash bucketing (configurable %). Logs control vs. challenger scores. Auto-promotes if challenger beats control by threshold; auto-rollbacks if performance degrades
- **Model Versioning** (`backend/app/ml/model_versioning.py`) — Snapshot management (timestamped `v_YYYYMMDD_HHMMSS/` directories), Git LFS integration, restore-from-snapshot rollback, automatic old-snapshot rotation (keep last N)
- **Production Training Notebook** (`colab/FraudSense_Production_Training.ipynb`) — End-to-end notebook that loads Kaggle datasets (IEEE-CIS, Credit Card, Synthetic, Custom), trains ALL 9 models, generates metrics + drift baseline + A/B config + model cards + performance plots + exportable .zip
- **New API Endpoints**: drift status/check, A/B status/set-challenger/evaluate, model versions, gitattributes
- **Retrain pipeline** now snapshots current models before overwriting
- **Health endpoint** reports drift readiness + A/B status
- **Scoring pipeline** integrated with A/B testing (hash-based traffic bucketing)

### Other Intended Items
- **FZ-T004 SIM Swap detection** — listed as active on the technique page but actually marked as a GAP needing provider API integration
- **Kafka streaming** — shown in the architecture diagram in README but not in docker-compose or any code
- **Neo4j** — docker-compose includes it but nothing in the code connects to it (graph is in-memory NetworkX)

---

## What We DON'T Have (not built / not present)

- **No real Stripe integration** — billing is fully stubbed
- **No Kafka** — shown in architecture diagram but absent from codebase
- **No Neo4j integration** — container exists in compose but no code uses it
- **No production deployment config** (Kubernetes, Terraform, etc.) — only docker-compose
- **No E2E tests** — only unit + integration + load tests
- **No mobile app** (Android/iOS)
- **No SMS/USSD gateway integration**
- **No real provider API integrations** (SIM swap, cross-border, USSD logs)
- **No webhook delivery mechanism** (webhook_url field exists on tenants table but no delivery code)
- **No background task queue** (Celery/Redis Queue) — retraining is synchronous/blocking
- **No data pipeline / ETL** — just the manual training CSV upload flow
- **No multi-language/i18n support**
- **No GDPR/regulatory compliance layer** (data retention policies, consent tracking)
- **No alert notification delivery** (email, SMS, push) — alerts exist in the database only
- **No usage metering background job** (usage_today counters update on each request but no reset scheduler)

---

## Tech Stack Summary

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11, FastAPI, uvicorn, SQLAlchemy async |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Zustand |
| Database | PostgreSQL 15 (primary), Redis 7 (cache/velocity) |
| ML/AI | scikit-learn, XGBoost, LightGBM, NetworkX, PyTorch (autoencoder) |
| Auth | JWT (python-jose), bcrypt (passlib), RBAC |
| Browser Ext | Chrome Manifest V3, vanilla JS |
| Container | Docker, docker-compose |
| CI/CD | GitHub Actions |
| Testing | pytest, locust |
| Billing | Stripe (stub only — not wired) |

## Key Architectural Details

- All ML models are embedded **in-process** within the FastAPI app (not a separate ML service). Models are loaded at startup via `model_manager.py` and live in memory for inference.
- The fraud scoring pipeline runs synchronously: feature engineering → weighted ensemble → community boost → gap detector boosts → risk level assignment. The pipeline also integrates A/B testing by hashing transaction IDs to assign them to control or challenger model groups, logging all results for comparison.
- A data drift detector runs alongside the scoring pipeline, comparing inference-time feature distributions against a training-time baseline. When significant drift is detected (PSI > 0.2, z-score shift > 0.5, or fraud rate drift > 3%), it flags the model for retraining.
- Model versioning creates timestamped snapshots before every retrain, enabling point-in-time rollback via the Models API.
- Entity resolution is SQL-based (graph built via SQL joins, not Neo4j). The Graph Analyzer constructs an in-memory NetworkX graph from entity relationship data.
- Community Intelligence cross-references phone numbers against a community-reported scam database with 6 categories (impersonation, phishing, loan_fraud, investment_fraud, advance_fee, other).
- Alert types (8 total) map directly to FZ-TXXX techniques via `technique_mapping.py`.
- The frontend is a single-page app using React Router v6 with both public routes (community, research, billing plans) and authenticated routes (dashboard, alerts, cases, etc.).
- API keys for community lookup are tier-enforced (free/starter/business/enterprise limits tracked in the database).
