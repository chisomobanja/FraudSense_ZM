# FraudSense ZM — Employee Onboarding Guide

> **Last updated:** June 2026  
> **Stack:** Python 3.11 + FastAPI · React 18 + TypeScript + Vite · PostgreSQL + Redis  
> **Purpose:** AI-powered fraud detection platform built for Zambian mobile money, fintech, and banking markets.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Directory Structure](#2-directory-structure)
3. [Backend — Models](#3-backend--models)
4. [Backend — API Routes](#4-backend--api-routes)
5. [Backend — Core](#5-backend--core)
6. [Backend — ML Module](#6-backend--ml-module)
7. [Backend — Services](#7-backend--services)
8. [Backend — Schemas (Pydantic)](#8-backend--schemas-pydantic)
9. [Backend — Migrations](#9-backend--migrations)
10. [Backend — Scripts](#10-backend--scripts)
11. [Frontend — Services & Context](#11-frontend--services--context)
12. [Frontend — Types](#12-frontend--types)
13. [Frontend — Pages](#13-frontend--pages)
14. [Frontend — Components](#14-frontend--components)
15. [Infrastructure](#15-infrastructure)
16. [CI/CD](#16-cicd)
17. [Design Documents](#17-design-documents)
18. [Tests](#18-tests)
19. [Key Workflows](#19-key-workflows)

---

## 1. Project Overview

FraudSense ZM is a **production-grade, multi-tenant fraud detection SaaS**. It combines:
- **Real-time ML scoring** (XGBoost classifier, Isolation Forest anomaly detector, behavioral baseline, NetworkX graph analysis)
- **Community intelligence** (crowdsourced scam reports with API keys for third-party lookup)
- **Screenshot annotation pipeline** (OCR-extracted mobile money screenshots → analyst labels → model retraining)
- **Analyst workspace** (alert triage, case management, entity relationship graphs)
- **Role-based access** (super_admin, admin, analyst, viewer, client)

The private app is a dense, dark-themed operational dashboard. The public site (under `/community/*`) is a marketing + free tool site with phone number lookup, scam reporting, and API plans.

---

## 2. Directory Structure

```
backend/
  app/
    __init__.py
    main.py                    # FastAPI app factory, middleware, router includes
    models/                    # SQLAlchemy ORM models (10 files)
    api/                       # Route handlers (10 files)
    core/                      # Auth, config, database, security
    ml/                        # ML model loading, scoring, training (7 files)
    services/                  # Business logic (6 files)
    schemas/                   # Pydantic request/response schemas (5 files)
  alembic/                     # DB migrations (6 versions)
  scripts/                     # entrypoint, train, seed, backup
  tests/                       # unit (5), integration (2), load (1)

frontend/
  src/
    main.tsx                   # React entry point
    App.tsx                    # Router (public + private routes)
    types/index.ts             # All TypeScript types/interfaces
    services/                  # API client, WebSocket service
    context/                   # Auth context, Theme context
    pages/                     # 15 page components
    components/
      Layout/                  # Sidebar, Header, Layout shell
      Common/                  # RiskBadge, ScoreBar, StatCard, Spinner
      ui/                      # button, progressive-blur, infinite-slider
      blocks/                  # hero-section-5

infra/
  nginx/nginx.conf             # Production reverse proxy
  Dockerfile                   # Backend container
  docker-compose.yml           # Local orchestration

design/
  01-public-sitemap.md         # Public site structure
  02-internal-ia.md            # Private app information architecture
  03-design-system.md          # Visual design tokens, components
  04-page-wireframes.md         # Page-level wireframes

.github/workflows/             # CI/CD pipelines
```

---

## 3. Backend — Models

All models live in `backend/app/models/`. They use SQLAlchemy 2.0 declarative base (`Base`).

### 3.1 `__init__.py`
Re-exports all model classes for Alembic auto-detection. Imports: `User`, `Tenant`, `Transaction`, `Alert`, `Case`, `CaseNote`, `Entity`, `EntityLink`, `ScreenshotSample`, `ScamReport`, `BusinessApiKey`, `ApiKeyUsageLog`.

### 3.2 `user.py` — User & Tenant
- **`Tenant`**: Multi-tenant organization. Fields: `id` (UUID), `name`, `slug` (unique), `is_active`, `created_at`, `updated_at`. Relationships: `users`, `transactions`, `cases`.
- **`User`**: Platform user with JWT auth. Fields: `id` (UUID), `tenant_id` (FK), `email` (unique), `hashed_password`, `full_name`, `role` (enum: super_admin, admin, analyst, viewer, client), `is_active`, `last_login`, `created_at`, `updated_at`. Relationships: `tenant`, `case_notes`.

**Key points:** Passwords are hashed via `passlib.context.CryptContext`. Role-based access enforced in `core/dependencies.py`.

### 3.3 `transaction.py`
- **`Transaction`**: Core scored transaction. Fields: `id` (UUID), `tenant_id`, `sender_account`, `receiver_account`, `sender_name` (nullable), `receiver_name` (nullable), `amount` (Numeric), `currency` (default ZMW), `payment_method`, `provider`, `merchant_category`, `location_city`, `location_country`, `ip_address`, `is_vpn`, `is_proxy`, `external_id`, `fraud_score` (Float, nullable), `anomaly_score`, `velocity_score`, `risk_level` (enum: critical/high/medium/low), `fraud_reasons` (JSON list), `recommended_action` (enum: allow/review/block), `processing_time_ms`, `status` (enum: pending/approved/flagged/declined/under_review), `created_at`, `updated_at`.

**Key points:** Stores raw plus all ML-derived scores. `fraud_reasons` is a JSON array of explanation strings.

### 3.4 `alert.py`
- **`Alert`**: Generated when a transaction exceeds risk threshold. Fields: `id`, `tenant_id`, `transaction_id` (nullable FK), `alert_type` (enum: high_risk_transaction, velocity_breach, anomaly_detected, account_takeover, fraud_ring, unusual_location, device_mismatch, large_transaction), `title`, `description`, `severity`, `priority` (1/2/3), `fraud_score`, `status` (enum: open, investigating, resolved_fraud, resolved_false_positive, escalated), `resolution_note`, `is_fraud_confirmed`, `metadata` (JSON), `created_at`, `updated_at`. Relation: `transaction`.

### 3.5 `case.py`
- **`Case`**: Investigation case that groups alerts, entities, transactions. Fields: `id`, `tenant_id`, `case_number` (unique, auto-generated FRA-YYYY-NNNN), `title`, `description`, `priority` (critical/high/medium/low), `status` (open, investigating, pending_evidence, escalated, closed_fraud, closed_cleared), `suspect_accounts` (JSON array), `tags` (JSON array), `total_amount_at_risk`, `transaction_count`, `created_at`, `updated_at`. Relationships: `notes`, `alerts`.
- **`CaseNote`**: Analyst notes on a case. Fields: `id`, `case_id` (FK), `author_id` (FK to User), `author_name`, `content`, `created_at`.

**Key point:** `case_number` auto-generates via a trigger-like Python function at creation time.

### 3.6 `entity.py`
- **`Entity`**: An intelligence profile (account, device, IP, merchant, person, org, phone). Fields: `id`, `tenant_id`, `entity_type` (enum), `external_id`, `display_name` (nullable), `risk_score`, `is_flagged`, `metadata` (JSON), `transaction_count`, `total_volume`, `first_seen`, `last_seen`, `created_at`.
- **`EntityLink`**: Edge between two entities in the relationship graph. Fields: `id`, `source_entity_id` (FK), `target_entity_id` (FK), `relation_type`, `strength` (Float), `metadata` (JSON), `first_seen`, `last_seen`, `created_at`.

### 3.7 `screenshot.py`
- **`ScreenshotSample`**: OCR-extracted mobile money screenshot for annotation. Fields: `id`, `tenant_id`, `image_url`, `status` (enum: pending, annotated, rejected), `ocr_confidence`, `ocr_raw_text` (nullable), `amount`, `sender_account`, `receiver_account`, `provider`, `payment_method`, `merchant_category`, `currency`, `is_fraud`, `notes`, `created_at`, `updated_at`.

**Key point:** This is the ground-truth label source for model retraining. Analysts verify OCR output and label fraud/legit.

### 3.8 `community.py`
- **`ScamReport`**: Publicly submitted scam report (crowdsourced). Fields: `id`, `phone_number`, `category` (enum), `description`, `evidence_urls` (JSON array), `evidence_description`, `status` (pending/verified/rejected), `review_notes`, `reporter_email` (nullable), `upvotes` (default 0), `ip_address` (nullable), `created_at`, `updated_at`.
- **`BusinessApiKey`**: API keys for third-party community DB access. Fields: `id`, `tenant_id` (nullable), `name`, `email`, `tier` (free/starter/business/enterprise), `key_hash`, `key_prefix`, `is_active`, `daily_limit`, `usage_today`, `total_lookups`, `last_used_at`, `created_at`, `updated_at`.
- **`ApiKeyUsageLog`**: Per-request log for API key usage tracking. Fields: `id`, `api_key_id` (FK), `endpoint`, `status_code`, `ip_address`, `created_at`.

---

## 4. Backend — API Routes

All route files live in `backend/app/api/`. Versioned under `/api/v1`. Each file uses an `APIRouter(prefix=...)`.

### 4.1 `auth.py` — `/api/v1/auth`
- **`POST /login`**: Accept `email`, `password`. Verify credentials, return JWT access token.
- **`POST /register`**: Create a new user account.
- **`GET /me`**: Return current authenticated user's profile.

**Auth flow:** Login → get JWT → pass as `Authorization: Bearer <token>` header. Token decoded in `core/dependencies.py`. Token includes `sub` (user_id), `role`, `tenant_id`.

### 4.2 `transactions.py` — `/api/v1/transactions`
- **`POST /score`**: Accept transaction payload → run through ML pipeline → return fraud score + reasons + recommended action. Creates a `Transaction` record. This is the core scoring endpoint.
- **`GET /`**: List transactions with pagination (`skip`, `limit`) and optional `risk_level` filter.
- **`GET /{id}`**: Get single transaction detail.

### 4.3 `alerts.py` — `/api/v1/alerts`
- **`GET /`**: List alerts with optional `status` filter.
- **`POST /{id}/resolve`**: Resolve an alert. Body: `status`, `resolution_note`, `is_fraud_confirmed`. Updates alert and creates a case note if linked to a case.

### 4.4 `cases.py` — `/api/v1/cases`
- **`GET /`**: List cases with optional `status` filter.
- **`POST /`**: Create a new case. Body: `title`, `description`, `priority`.
- **`PUT /{id}`**: Update case status.
- **`POST /{id}/notes`**: Add a note to a case.
- **`POST /{id}/analyse`**: Run AI analysis on a case — aggregates linked entities, alerts, transactions, then calls an LLM (or analysis service) to generate a structured brief with pattern, confidence, SAR draft, etc.

### 4.5 `entities.py` — `/api/v1/entities`
- **`GET /`**: List entities with optional `entity_type` and `flagged_only` filters.
- **`GET /{id}`**: Get single entity detail.
- **`GET /{id}/network`**: Get entity's relationship graph (depth parameter controls hops). Returns nodes + edges.

### 4.6 `screenshots.py` — `/api/v1/screenshots`
- **`GET /pending`**: List screenshots awaiting annotation (paginated).
- **`GET /stats`**: Annotation statistics (total, pending, annotated, rejected, fraud_count, legit_count, retrain counters).
- **`GET /{id}`**: Get single screenshot detail.
- **`POST /{id}/annotate`**: Save analyst annotation (amount, accounts, provider, fraud label).
- **`POST /{id}/reject`**: Mark screenshot as rejected with reason.

### 4.7 `models.py` — `/api/v1/models` (Admin only)
- **`GET /performance`**: Current model metrics (classifier precision/recall/F1/AUC, anomaly rate, feature importance, graph node/edge count, training summary).
- **`GET /history`**: Last 10 model versions.
- **`POST /retrain`**: Trigger async background retraining.
- **`POST /rollback/{version}`**: Rollback to a previous model version.

### 4.8 `users.py` — `/api/v1/users` (Admin only)
- **`GET /`**: List all users for the tenant.
- **`POST /`**: Create a new user.
- **`PUT /{id}`**: Update user (toggle active, change role).

### 4.9 `community.py` — `/api/v1/community`
- **`GET /stats`**: Community DB statistics (total/pending/verified reports, unique numbers).
- **`GET /lookup/{phone_number}`**: Public endpoint — search reports for a phone number. Returns risk level, confidence score, reports list.
- **`GET /reports`**: List recent reports (paginated, optional status filter).
- **`POST /reports`**: Submit a new scam report.
- **`POST /reports/{id}/upload`**: Upload evidence file for a report.
- **`POST /reports/{id}/upvote`**: Upvote a report.
- **`POST /keys`**: Generate a new API key.
- **`GET /keys`**: List API keys (for moderation panel).
- **`PUT /keys/{id}`**: Update API key (toggle active).
- **`GET /moderation/stats`**: Moderation statistics.
- **`GET /moderation/reports`**: List reports for moderation with status filter.
- **`PUT /moderation/reports/{id}`**: Moderate a report (verify/reject with notes).

### 4.10 `dashboard.py` — `/api/v1/dashboard`
- **`GET /overview`**: Aggregate KPIs (transactions_24h, total_transactions, fraud_detected_24h, fraud_rate_24h, open_alerts, open_cases, avg_score_time_ms).
- **`GET /fraud-trend`**: Daily fraud rate for last N days.
- **`GET /risk-distribution`**: Count of transactions per risk level.
- **`GET /top-merchants`**: Merchant categories by avg fraud score + transaction count.
- **`GET /recent-activity`**: Most recent N transactions with key fields.

---

## 5. Backend — Core

Files in `backend/app/core/` provide foundational plumbing.

### 5.1 `config.py` — Settings
Uses `pydantic-settings` (`BaseSettings`). Reads from environment variables with `.env` fallback.
Key settings:
- `DATABASE_URL`, `REDIS_URL`
- `SECRET_KEY`, `ALGORITHM` (HS256), `ACCESS_TOKEN_EXPIRE_MINUTES`
- `ML_MODEL_PATH`, `ML_USE_PRETRAINED`
- `ZAMBIAN_PROVIDERS`, `ZAMBIAN_CITIES` (domain-specific constants)
- `CORS_ORIGINS`
- `COMMUNITY_API_KEY_SALT`, `COMMUNITY_REPORT_UPLOAD_DIR`
- `RETRAIN_MIN_SAMPLES`, `RETRAIN_EVERY_N`, `TRAINING_CAP`

### 5.2 `database.py` — Session
- Creates async SQLAlchemy engine + session factory.
- `get_db()`: FastAPI dependency that yields an async session.
- `init_db()`: Creates all tables.

### 5.3 `dependencies.py` — Auth & Permissions
- `get_current_user()`: Decodes JWT from `Authorization` header, loads user from DB. Used as a dependency on all protected routes.
- `require_role(...)`: Dependency factory that checks user has one of the required roles.
- `require_active_user()`: Ensures user account is active.
- `get_tenant_id()`: Extracts tenant from authenticated user for multi-tenant filtering.

---

## 6. Backend — ML Module

Files in `backend/app/ml/` implement the ML scoring and training pipeline.

### 6.1 `__init__.py`
Re-exports `FraudDetectionEngine` singleton for use across the app.

### 6.2 `engine.py` — FraudDetectionEngine
Central ML orchestrator. Manages model lifecycle:
- **`load_models()`**: Loads all sub-models from disk or creates pretrained defaults.
- **`score_transaction(transaction_data)`**: Runs all models → aggregates scores → returns risk level + reasons + action.
- **`get_performance()`**: Returns current metrics for all models.
- **`retrain(session, min_samples)`**: Collects annotated samples, trains models, saves versioned artifacts.
- **`rollback(version)`**: Loads a previous model version from disk.
- **`get_version_history()`**: Returns last 10 model snapshots.

Score aggregation logic:
1. Fraud classifier outputs a probability (0-1).
2. Anomaly detector outputs an anomaly score.
3. Velocity analyzer checks historical patterns.
4. Graph analyzer checks entity networks.
5. Weights combine into final score.
6. Thresholds determine risk level (critical ≥ 0.85, high ≥ 0.75, medium ≥ 0.45, low < 0.45).

### 6.3 `classifier.py` — FraudClassifier
- Uses **XGBoost** (`xgboost.XGBClassifier`).
- Features: amount, payment_method (one-hot), provider (one-hot), merchant_category (one-hot), is_vpn, is_proxy, hour_of_day, day_of_week, account_age_days (if available), velocity_features.
- Methods: `load()`, `predict()`, `train(X, y)`, `get_feature_importance()`, `get_metrics()`.
- Metrics tracked: precision, recall, F1, AUC-ROC.

### 6.4 `anomaly.py` — AnomalyDetector
- Uses **scikit-learn** `IsolationForest` or `EllipticEnvelope`.
- Feature set: amount, hour, day, provider_freq, merchant_freq.
- Methods: `load()`, `predict()`, `train(X)`.
- Output: anomaly score (0-1), where higher = more anomalous.

### 6.5 `behavioral.py` — BehavioralModel
- Baseline deviation model: builds per-account behavioral profile (avg amount, frequency, typical hours, common providers).
- Methods: `load()`, `predict(transaction)`, `train(transactions)`.
- Output: deviation score (0-1) — how much this transaction deviates from the account's historical pattern.

### 6.6 `graph.py` — GraphAnalyzer
- Uses **NetworkX** for entity relationship analysis.
- Builds graph from Entity + EntityLink data.
- Methods: `load()`, `analyze(account)`, `detect_rings()`.
- Output: ring detection flag, connected node count, cluster density.
- Analyzes: shared devices, shared IPs, circular transaction patterns, velocity across linked accounts.

### 6.7 `velocity.py` — VelocityAnalyzer
- Sliding window analysis over recent transactions.
- Checks: transaction frequency per account, per IP, per device; amount acceleration; geographic velocity (impossible travel).
- Methods: `load()`, `analyze(transaction, recent_txns)`, `train(transactions)`.
- Output: per-signal velocity scores (0-1), aggregated velocity score.

---

## 7. Backend — Services

Services in `backend/app/services/` contain business logic extracted from route handlers.

### 7.1 `auth_service.py`
- `authenticate_user(db, email, password)`: Lookup user by email, verify password hash, update `last_login`. Returns user or None.
- `create_access_token(data)`: Create JWT with `sub`, `role`, `tenant_id`, `exp`.
- `create_user(db, user_data)`: Hash password, create User record.

### 7.2 `transaction_service.py`
- `score_transaction(db, transaction_data, tenant_id)`: Calls `FraudDetectionEngine.score_transaction()`, creates/returns `Transaction` record, generates alert if threshold exceeded.
- `list_transactions(db, tenant_id, skip, limit, risk_level)`: Paginated query with optional risk filter.

### 7.3 `alert_service.py`
- `create_alert(db, transaction, score_result)`: Creates Alert from a high-risk transaction. Determines alert_type from fraud_reasons.
- `resolve_alert(db, alert_id, status, note)`: Updates alert, creates case note if linked.
- `list_alerts(db, tenant_id, status)`: Filtered query.

### 7.4 `case_service.py`
- `create_case(db, tenant_id, data)`: Generates `case_number` (FRA-YYYY-NNNN), creates case, auto-links alerts if transaction IDs provided.
- `add_note(db, case_id, user, content)`: Creates CaseNote.
- `analyse_case(db, case_id)`: Calls graph + ML services to generate structured analysis brief.

### 7.5 `entity_service.py`
- `list_entities(db, tenant_id, filters)`: Paginated entity query.
- `get_entity_network(db, entity_id, depth)`: BFS traversal of EntityLink graph to depth N. Returns nodes + edges.

### 7.6 `community_service.py`
- `lookup_phone(db, phone_number)`: Search ScamReport by phone, aggregate into `LookupResult` (report_count, verified_count, confidence_score, risk_level, categories).
- `submit_report(db, data)`: Create ScamReport, handle evidence upload.
- `moderate_report(db, report_id, status, notes)`: Update status + notes.
- `create_api_key(db, data)`: Generate key (prefix + random + hash), store hash, return raw key once.
- `log_api_usage(db, api_key_id, endpoint, status_code, ip)`: Record usage for rate limiting and billing.

---

## 8. Backend — Schemas (Pydantic)

Schemas in `backend/app/schemas/` define request/response shapes for the API.

### 8.1 `auth.py`
- `LoginRequest(email, password)`
- `TokenResponse(access_token, token_type)`
- `UserCreate(email, password, full_name, role)`, `UserResponse(id, email, full_name, role, ...)`
- `RegisterRequest(email, password, full_name, tenant_name)`

### 8.2 `transaction.py`
- `TransactionScoreRequest` — all fields needed for scoring (sender/receiver account, amount, provider, etc.)
- `TransactionResponse` — full transaction with all scores
- `TransactionListResponse` — paginated list wrapper

### 8.3 `alert.py`
- `AlertResponse`, `AlertListResponse`
- `AlertResolveRequest(status, resolution_note, is_fraud_confirmed)`

### 8.4 `case.py`
- `CaseCreate(title, description, priority)`
- `CaseUpdate(status)`
- `CaseResponse` — includes nested notes, suspect_accounts, tags, transaction_count
- `CaseNoteCreate(content)`, `CaseNoteResponse`

### 8.5 `community.py`
- `ScamReportSubmit(phone_number, category, description, reporter_email, evidence_description)`
- `ScamReportResponse`
- `LookupResponse(phone_number, report_count, verified_count, confidence_score, risk_level, categories, reports)`
- `ApiKeyCreate(name, email, tier)`, `ApiKeyResponse`
- `ModerationReview(status, review_notes)`

---

## 9. Backend — Migrations

Six Alembic migration files covering the schema evolution:

| Revision | Description |
|----------|-------------|
| `001_initial` | Core tables: tenants, users, transactions, alerts, cases, case_notes, entities, entity_links |
| `002_community` | Community tables: scam_reports, business_api_keys, api_key_usage_logs |
| `003_review_fields` | Added `review_notes` to scam_reports, `resolution_note`/`is_fraud_confirmed` to alerts |
| `004_screenshot_samples` | Added `screenshot_samples` table for OCR annotation pipeline |
| `005_osint` | Added `osint_lookups` table (OSINT data enrichment) |
| `006_screenshot_improvements` | Added `currency` field to screenshot_samples, index improvements |

---

## 10. Backend — Scripts

### `scripts/entrypoint.sh`
Container startup script. Runs Alembic migrations, optionally seeds data, then starts Uvicorn.

### `scripts/train_models.py`
CLI script to manually trigger model training. Options: `--force` (ignore min sample threshold), `--version` (tag the version).

### `scripts/seed_data.py`
Development seeding script. Creates: default tenant, admin user, sample transactions, alerts, cases, entities, community reports.

### `scripts/backup_db.sh`
Postgres pg_dump wrapper. Compresses + timestamps backups.

---

## 11. Frontend — Services & Context

### 11.1 `services/api.ts`
API client instances grouped by domain:
- `authApi`: `login()`, `register()`, `me()`
- `transactionsApi`: `list()`, `score()`, `get()`
- `alertsApi`: `list()`, `resolve()`
- `casesApi`: `list()`, `create()`, `update()`, `addNote()`, `analyse()`
- `entitiesApi`: `list()`, `get()`, `network()`
- `screenshotsApi`: `pending()`, `stats()`, `get()`, `annotate()`, `reject()`
- `modelsApi`: `performance()`, `history()`, `retrain()`, `rollback()`
- `usersApi`: `list()`, `create()`, `update()`
- `dashboardApi`: `overview()`, `fraudTrend()`, `riskDistribution()`, `topMerchants()`, `recentActivity()`
- `communityApi`: `stats()`, `lookup()`, `reports()`, `submitReport()`, `uploadEvidence()`, `upvote()`, `createKey()`, `listKeys()`, `updateKey()`, `moderationStats()`, `moderationReports()`, `reviewReport()`

All use a shared Axios instance with base URL from `VITE_API_URL` env var + `/api/v1` prefix.

### 11.2 `services/websocket.ts`
WebSocket service for real-time transaction feed.
- `connect()`: Opens WS connection to `VITE_WS_URL`/ws.
- `subscribe(callback)`: Registers a message handler.
- `isConnected`: Boolean property checked by Header.
- Auto-reconnect on disconnect with exponential backoff.

### 11.3 `context/AuthContext.tsx`
React context providing:
- `user` (User object | null), `login(email, password)`, `logout()`, `loading`
- On mount, checks localStorage for token, calls `/auth/me` to validate.
- `login()` stores token in localStorage.

### 11.4 `context/ThemeContext.tsx`
React context for dark/light theme toggle. Defaults to dark. Persisted in localStorage.

---

## 12. Frontend — Types

All interfaces in `frontend/src/types/index.ts`:

| Interface | Key Fields |
|-----------|-----------|
| `RiskLevel` | `"critical" \| "high" \| "medium" \| "low"` |
| `TransactionStatus` | `"pending" \| "approved" \| "flagged" \| "declined" \| "under_review"` |
| `Transaction` | id, sender/receiver account/name, amount, currency, provider, fraud_score, risk_level, fraud_reasons, status, processing_time_ms, created_at |
| `AlertStatus` | `"open" \| "investigating" \| "resolved_fraud" \| "resolved_false_positive" \| "escalated"` |
| `Alert` | id, alert_type, title, description, severity, priority, fraud_score, status, metadata, created_at |
| `CasePriority` / `CaseStatus` | priority: critical/high/medium/low; status: open/investigating/pending_evidence/escalated/closed_fraud/closed_cleared |
| `Case` | id, case_number, title, description, priority, status, suspect_accounts, tags, notes[], total_amount_at_risk, created_at |
| `User` / `UserRole` | id, email, full_name, role (super_admin/admin/analyst/viewer/client), is_active, tenant_id |
| `DashboardOverview` | transactions_24h, total_transactions, fraud_detected_24h, fraud_rate_24h, open_alerts, open_cases |
| `LiveTransaction` | event name + data payload with id, amount, currency, sender_account, risk_level, fraud_score |
| `ScamReport` / `BusinessApiKey` | community DB types (see community models) |
| `CommunityModerationStats` | total/pending/verified/rejected reports, active_keys, total_lookups |

---

## 13. Frontend — Pages

Each page component lives in `frontend/src/pages/`. Descriptions of core logic:

### 13.1 `Dashboard.tsx`
- **Purpose:** Command center with KPIs, charts, live feed, community lookup.
- **Data:** Fetches 5 endpoints in parallel on mount + 30s polling interval.
- **WebSocket:** Connects to WS for live transaction stream; auto-refreshes KPIs on high/critical events.
- **Charts:** Recharts AreaChart (14-day fraud trend), BarChart (risk distribution), merchant risk bars.
- **Community Lookup:** Inline phone number lookup via `communityApi.lookup()`.
- **States:** PageLoader while loading, empty state for no data, error inline for lookup failures.

### 13.2 `Transactions.tsx`
- **Purpose:** Transaction history table + "Score Transaction" modal.
- **Modal form:** 12 fields (sender/receiver, amount, provider, merchant, location, IP, VPN/proxy flags). Submits to `transactionsApi.score()`.
- **Score result display:** Fraud score % with risk color, anomaly + velocity breakdown, fraud reasons list, recommended action.
- **Table:** 9 columns, paginated (50/page), filterable by risk level, searchable by account/provider.
- **States:** PageLoader, empty state with CTA, error on score form.

### 13.3 `Alerts.tsx`
- **Purpose:** Triage queue with expand/collapse for detail.
- **Expand:** Shows description, metadata grid (up to 6 key-value pairs), resolve controls.
- **Resolve flow:** Click "Resolve Alert" → textarea for note → "Confirm Fraud" or "False Positive" buttons.
- **Filter:** Pills for All / Open / Investigating / Resolved (fraud) / Resolved (false positive).
- **States:** PageLoader, empty state with icon.

### 13.4 `Cases.tsx`
- **Purpose:** Full investigation workspace with split-panel (queue + detail).
- **Layout:** Left sidebar (case queue, priority-sorted, selectable) + right workspace.
- **Create case:** Inline form with title, description, priority select.
- **Workspace:** Metric boxes (transactions, suspects, exposure), description, status controls, "Run Fraud Analysis" button, connected entities, timeline/notes with add-note input.
- **Analysis result:** `CaseAnalysisPanel` sub-component — pattern, confidence, risk_summary, key_indicators, ml_signals, fraud ring detection, recommended action, collapsible SAR draft.
- **States:** PageLoader, empty queue, "select a case" prompt.

### 13.5 `Entities.tsx`
- **Purpose:** Entity intelligence with relationship graph viewer.
- **Layout:** Split-panel — entity queue (left) + workspace (right).
- **Filters:** Type pills (Account/Device/IP/Merchant/Phone) + "Flagged Only" toggle.
- **Entity workspace:** Risk scorebar, profile summary (transactions, first/last seen, status, cluster signal), suspicious cluster summary, relationship ledger table, graph preview card.
- **Network loading:** On entity select, fetches relationship graph (depth 2) from `entitiesApi.network()`.

### 13.6 `Users.tsx`
- **Purpose:** Admin user management.
- **Table:** Name, email, role, tenant, last login, active status, enable/disable toggle.
- **Create modal:** Full name, email, password, role select (admin/analyst/viewer/client). Uses `usersApi.create()`.
- **Role gating:** Only visible to super_admin and admin.
- **States:** PageLoader, empty state with "Add User" CTA, error on create form.

### 13.7 `Models.tsx`
- **Purpose:** ML model performance dashboard (admin only).
- **Status strip:** 4 model cards (Fraud Classifier XGBoost, Anomaly Detector Isolation Forest, Behavioral Model, Graph Analyzer NetworkX) showing Live/Off status + key metrics.
- **Classifier metrics:** Precision, Recall, F1, AUC-ROC in grid + active model version + last loaded time.
- **Training section:** Fraud/legit sample counts, total annotated, fraud density, retrain button.
- **Feature importance:** Horizontal bar chart (Recharts).
- **Version history:** Table with tag, timestamp, samples, AUC, rollback button.
- **States:** PageLoader, no data handling.

### 13.8 `Screenshots.tsx`
- **Purpose:** Screenshot annotation workstation.
- **Layout:** Stats bar (review queue, annotated, next retrain, fraud density) → horizontal split: pending list (left, 320px) + image preview + annotation form (right).
- **Annotation flow:** Select screenshot → image preview loads → form pre-fills OCR data → analyst corrects amount/accounts/provider → selects Legitimate/Fraudulent → "Confirm & Save" or "Reject Sample".
- **States:** Loading per image fetch, empty queue state.

### 13.9 `Community.tsx`
- **Purpose:** Public marketing landing page (unauth).
- **Hero:** Large headline + free number lookup form + stats strip.
- **Sections:** Two CTA cards (Report a Scam Number, API & Integrations) + footer.
- **Auth-aware:** Shows "Go to Platform" if logged in, "Sign In / Request Access" otherwise.
- **Stateless** — just navigation hub.

### 13.10 `CommunityLookup.tsx`
- **Purpose:** Public phone number lookup page.
- **Lookup form:** Input + search button → calls `GET /community/lookup/{number}`.
- **Result display:** Phone number, risk badge (CLEAN/LOW/MEDIUM/HIGH), stats grid (reports, verified, confidence, categories), report list with expand/collapse, evidence links, upvote buttons.
- **Auto-lookup:** Reads `?number=` query param on mount.
- **States:** Loading, error message, "no reports" clean state.

### 13.11 `CommunityReport.tsx`
- **Purpose:** Public scam report submission.
- **Form:** Phone number, category dropdown, description textarea, optional email, optional file upload (JPEG/PNG/WebP/PDF, max 10MB).
- **Success state:** Green banner with report ID.
- **Recent reports:** Table showing last 10 submissions (phone, category, status, date, upvotes).
- **States:** Submitting, uploading, error alert.

### 13.12 `CommunityApi.tsx`
- **Purpose:** Public API plans and key generation.
- **Tier grid:** Free / Starter ($99/mo) / Business ($499/mo, highlighted) / Enterprise (Custom).
- **Key generation form:** Company name, email, plan select → creates key via `POST /community/keys` → displays raw key once with copy button.
- **Quick start:** cURL example showing API usage.

### 13.13 `CommunityOps.tsx`
- **Purpose:** Moderation console (authenticated analysts).
- **Layout:** Stats (6 metric cards) → moderation queue (left) + review panel (right) + API key management table (bottom).
- **Review flow:** Select report → view narrative + evidence + reviewer notes → Verify or Reject with notes.
- **API keys table:** Customer, plan, usage today/total, last used, status toggle (admin only).
- **States:** PageLoader, empty queue per filter.

### 13.14 `Research.tsx`
- **Purpose:** Security research articles hub.
- **Empty state:** The `ARTICLES` array is currently empty — placeholder UI only. Category filters and article cards render nothing until content is added.
- **Article view:** `ArticleView` sub-component renders: category, status (ongoing pulsing dot), title, subtitle, author/date/read-time, tags, body sections, footer.

### 13.15 `Login.tsx`
- **Purpose:** Authentication page.
- **Layout:** Left brand panel (hidden on mobile: "AI-Powered Fraud Intelligence") + right form.
- **Form:** Email + password with show/hide toggle.
- **Error handling:** Inline error banner. Loading state with "AUTHENTICATING..." button.

---

## 14. Frontend — Components

### 14.1 Layout Components

**`Layout.tsx`** — App shell: flex row with `<Sidebar />` + `<main><Outlet /></main>`. Sidebar is always visible on desktop.

**`Sidebar.tsx`** — 10 nav items with Lucide icons:
- Dashboard `/`, Transactions `/transactions`, Alerts `/alerts`, Cases `/cases`, Entities `/entities`, Annotation `/screenshots`, ML Models `/models` (admin), Users `/users` (admin), Research `/research`, Community Ops `/community-ops`
- Active state detection via `location.pathname.startsWith(to)`.
- `AlertBadge()` sub-component: red "!" indicator on Alerts nav.
- User info card at bottom with role display + Sign Out button.

**`Header.tsx`** — Page header component:
- Props: `title`, `subtitle`, `action` (ReactNode for buttons).
- Displays: page title + subtitle (left), action slot, live clock (en-ZM format), WS connection status (LIVE/OFFLINE with pulsing dot), theme toggle (dark/light).

### 14.2 Common Components

**`RiskBadge.tsx`** — Color-coded risk level pill. Levels: critical (fraud-red), high (#FF5722 orange), medium (warning yellow), low (safe green). Sizes: sm (default, 10px), md.

**`ScoreBar.tsx`** — Horizontal progress bar with color thresholds: 0-44% green, 45-74% yellow, 75-84% orange, 85%+ red. Optional percentage label.

**`StatCard.tsx`** — Dashboard metric card. Props: `label`, `value`, `icon` (LucideIcon), `accent` (color), `sub` (subtitle).

**`Spinner.tsx`** / **`PageLoader.tsx`** — Tailwind spinner animation. PageLoader centers spinner with "Loading..." text in a 256px-tall container.

### 14.3 UI Components

**`button.tsx`** — shadcn/ui-style Button component with `class-variance-authority` for variants (default, destructive, outline, secondary, ghost, link) and sizes (default, sm, lg, icon). Uses `@radix-ui/react-slot` for `asChild` prop.

**`progressive-blur.tsx`** — `ProgressiveBlur` component: layered backdrop-filter blur with gradient mask. Configurable direction (top/right/bottom/left), number of layers, blur intensity. Uses `framer-motion` for rendering.

**`infinite-slider.tsx`** — `InfiniteSlider` component: auto-scrolling carousel using `framer-motion` `useMotionValue` + `animate`. Configurable gap, duration, direction (horizontal/vertical), reverse, hover speed change.

### 14.4 Blocks

**`hero-section-5.tsx`** — Marketing hero section with: fixed nav header (scroll-aware glassmorphism), hero headline + subtitle + dual CTAs, background video, logo slider (InfiniteSlider with company logos), ProgressiveBlur edge fades. Mostly template content (placeholder video, generic company logos).

---

## 15. Infrastructure

### 15.1 `infra/nginx/nginx.conf` (Production Reverse Proxy)
- Upstreams: `backend` (127.0.0.1:8000), `frontend` (127.0.0.1:3000).
- Rate limiting: 10 requests/second per IP (`limit_req_zone`).
- `/api/` → proxy to backend (with `X-Forwarded-*` headers, CORS headers, 60s proxy timeout).
- `/` (static files) → proxy to frontend (`index.htm` fallback for SPA routing).
- Security headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `X-XSS-Protection: 0`, `Referrer-Policy: strict-origin-when-cross-origin`.
- SSL placeholder comment for certbot.

### 15.2 `frontend/nginx.conf` (Frontend Container)
- Serves `/usr/share/nginx/html` (Vite build output).
- `/api/` → proxy to `http://backend:8000` (container-to-container).
- `/ws` → WebSocket proxy to `http://backend:8000`.
- `/health` → proxy to backend health endpoint.
- Static assets: `Cache-Control: public, immutable, max-age=31536000` (1-year cache for hashed files).
- SPA fallback: `try_files $uri /index.htm`.

### 15.3 `infra/Dockerfile` (Backend)
- Multi-stage: base (Python 3.11-slim + deps) → build (install from requirements) → final (copy app + scripts).
- Installs: `uvicorn[standard]`, `sqlalchemy`, `psycopg2-binary`, `redis`, `alembic`, `pydantic-settings`, `python-jose`, `passlib`, `xgboost`, `scikit-learn`, `networkx`, `python-multipart`, `Pillow`, `pytesseract`, `python-dotenv`.
- Healthcheck: `curl --fail http://localhost:8000/health || exit 1`.
- Entrypoint: `scripts/entrypoint.sh` (runs migrations then starts uvicorn).

### 15.4 `docker-compose.yml` (Local Dev)
Services:
- `db`: PostgreSQL 15, port 5432, named volume `postgres_data`.
- `redis`: Redis 7-alpine, port 6379.
- `backend`: builds from `infra/Dockerfile`, ports 8000, depends on db+redis, env vars from `.env`.
- `frontend`: builds from `frontend/Dockerfile`, port 80, depends on backend, `VITE_API_URL` build arg.

---

## 16. CI/CD

GitHub Actions workflows in `.github/workflows/`:
- `backend-ci.yml`: Runs on push to main + PRs. Steps: setup Python, install deps, run linter (flake8), run unit tests (pytest), run integration tests.
- `frontend-ci.yml`: Setup Node 20, install deps, run lint (eslint), type-check (tsc), build (vite build), run tests (vitest).
- `deploy.yml`: On push to main. Builds + pushes Docker images to registry, deploys via SSH/docker-compose on production server.

---

## 17. Design Documents

### `01-public-sitemap.md`
Single-page enterprise site structure: Nav → Hero → Platform Overview (5 pillars) → Fraud Lifecycle (6-step flow) → Product Pillars (5 deep-dives) → Industry Use Cases → Community Intelligence → Screenshot Intelligence → Trust & Proof → API & Pricing → Footer.

### `02-internal-ia.md`
Private app information architecture. Describes sidebar groups (Overview, Detection, Investigations, Intelligence, Admin), page-level IA for each route, permission matrix (analyst/admin/super_admin), keyboard shortcuts (Ctrl+K search, J/K navigation, etc.). Notes: `/screenshots` is flagged as dead link (sidebar entry but route doesn't exist in App.tsx), `/research` is empty stub.

### `03-design-system.md`
Visual design tokens: dark palette (`--void` #060E1A, `--surface` #071120, `--elevated` #0F2035), signal colors (fraud red, warning amber, safe green, info blue), typography (Anton for display, Montserrat for body, JetBrains Mono for data), spacing (4px base unit), border radius conventions, shadows, motion durations, z-index scale. Component patterns: panels, tables, badges, buttons, filter pills, inputs, score bar.

### `04-page-wireframes.md`
ASCII wireframe diagrams for: public community site (hero, platform preview, fraud lifecycle, pricing), private dashboard (KPI rail, charts, live stream, merchant heat), cases (queue + workspace + tabs), entities (table with expandable rows + relationships + clusters), community ops (queue + review panel + API keys table).

---

## 18. Tests

### Unit Tests (`backend/tests/unit/`)
| File | Tests |
|------|-------|
| `test_models.py` | ORM model creation, relationships, constraints, enum values |
| `test_ml_engine.py` | `FraudDetectionEngine` scoring, model loading, retraining, rollback |
| `test_velocity.py` | Velocity analyzer: frequency checks, amount acceleration, impossible travel |
| `test_community_service.py` | Phone lookup, report submission, API key generation, moderation |
| `test_schemas.py` | Pydantic validation: required fields, type coercion, nested validation |

### Integration Tests (`backend/tests/integration/`)
| File | Tests |
|------|-------|
| `test_api.py` | Full API flow: register → login → score transaction → check alert → create case → add note → resolve |
| `test_community_api.py` | Public endpoints: lookup, report submission + upload, API key creation + usage, moderation |

### Load Tests (`backend/tests/load/`)
| File | Tests |
|------|-------|
| `locustfile.py` | Locust scenarios: scoring endpoint (main load), dashboard overview, alert listing. Simulates analyst traffic patterns. |

---

## 19. Key Workflows

### 19.1 End-to-End Fraud Detection
1. Transaction submitted via `POST /api/v1/transactions/score` (from dashboard modal or external API).
2. `transaction_service.score_transaction()` calls `FraudDetectionEngine.score_transaction()`.
3. Engine runs all 4 models (XGBoost, Isolation Forest, behavioral baseline, velocity analyzer) + graph analyzer.
4. Scores combined → risk level determined → reasons generated → action recommended.
5. `Transaction` record created. If risk is high/critical → `alert_service.create_alert()` generates an Alert.
6. Alert appears in the alert queue for analyst triage.

### 19.2 Investigation Workflow
1. Analyst sees alert → expands → reads reasons → clicks "Resolve Alert".
2. Chooses "Confirm Fraud" or "False Positive" with optional note.
3. Alert status updated. If confirmed fraud → links to existing or new Case.
4. On Cases page, analyst can create case → add notes → link entities → run AI analysis.
5. Analysis generates structured brief with pattern classification, confidence, SAR draft.

### 19.3 Screenshot Annotation & Retraining Loop
1. Screenshots uploaded (via community reporting or internal tools) → OCR extracts text.
2. Analyst opens Screenshots page → sees pending queue → selects screenshot → reviews OCR output.
3. Corrects fields (amount, accounts, provider) → labels as Legitimate or Fraudulent → saves annotation.
4. When enough new annotated samples accumulate (threshold configurable), `POST /models/retrain` triggers.
5. Retraining pipeline: loads all annotated screenshots → trains XGBoost + retrains anomaly/behavioral models → saves versioned artifact → updates live models.

### 19.4 Community Intelligence Pipeline
1. Public user submits scam report via `/community/report` (optionally with evidence).
2. Report enters pending queue in Community Ops moderation panel.
3. Analyst reviews: reads description, checks evidence, writes notes → Verifies or Rejects.
4. Verified reports appear in public lookup results and boost confidence scores.
5. Businesses can get API keys (via `/community/api`) to integrate lookups into their own apps.
6. API usage tracked per key for rate limiting and billing.

---

## Quick Reference

| Command | Purpose |
|---------|---------|
| `docker-compose up` | Start full local dev stack |
| `cd backend && uvicorn app.main:app --reload` | Start backend alone |
| `cd frontend && npm run dev` | Start frontend dev server |
| `cd backend && alembic upgrade head` | Run migrations |
| `cd backend && pytest` | Run tests |
| `docker-compose exec backend python scripts/train_models.py` | Manual retrain |
| `docker-compose exec backend python scripts/seed_data.py` | Seed dev data |

**Environment variables needed**: `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `VITE_API_URL`, `VITE_WS_URL`. See `.env.example` at project root.
