# FraudSense Labs - Open Fraud Research Platform

Production-grade AI fraud detection platform built for African financial markets. Designed to start as a fraud detection service and scale into a Palantir-style data intelligence company.

## Documentation

The current codebase documentation lives in [docs/README.md](/home/chisomo/Desktop/Projects/FraudSense_ZM/docs/README.md).

Start there if you want the repo explained from the actual code instead of older project notes.

Production deploy guidance lives in [docs/production-deploy.md](/home/chisomo/Desktop/Projects/FraudSense_ZM/docs/production-deploy.md).

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         FraudSense Platform                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌──────────────┐   REST/WS    ┌──────────────────────────────┐  │
│  │   React/TS   │ ──────────▶  │      FastAPI Backend          │  │
│  │  Frontend    │              │   (Python 3.11 + uvicorn)     │  │
│  │  Port 3000   │              │         Port 8000             │  │
│  └──────────────┘              └──────────┬───────────────────┘  │
│                                           │                       │
│              ┌────────────────────────────┼────────────────┐      │
│              │                            │                │      │
│    ┌─────────▼──────┐     ┌──────────────▼───┐  ┌────────▼───┐  │
│    │  PostgreSQL 15  │     │   Redis 7         │  │  Kafka 3.4 │  │
│    │  (Primary DB)   │     │  (Cache/Velocity) │  │  (Streaming│  │
│    │  Port 5432      │     │   Port 6379       │  │  Port 9092)│  │
│    └────────────────┘     └──────────────────┘  └────────────┘  │
│                                                                   │
│  ML Engine (embedded in backend):                                 │
│  ┌──────────┐ ┌─────────────┐ ┌──────────────┐ ┌─────────────┐  │
│  │ XGBoost  │ │  Isolation  │ │  Behavioral  │ │   Graph     │  │
│  │Classifier│ │   Forest    │ │   Model      │ │  Analyzer   │  │
│  └──────────┘ └─────────────┘ └──────────────┘ └─────────────┘  │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
```

---

## Quick Start

### Prerequisites
- Docker + Docker Compose v2+
- 8GB RAM recommended (for ML model training)

### One-command startup

```bash
# Clone and start
git clone <repo>
cd FraudSense_ZM

# Copy environment (defaults work out of the box)
cp .env.example .env

# Launch everything
docker-compose up --build
```

On first run, the backend will:
1. Run Alembic migrations (create all tables)
2. Train ML models on 50,000 synthetic transactions (~60-90 seconds)
3. Seed the database with sample data
4. Start the API server

### Access the platform

| Service | URL |
|---------|-----|
| Frontend Dashboard | http://localhost:3000 |
| API (Swagger docs) | http://localhost:8000/docs |
| API (ReDoc) | http://localhost:8000/redoc |
| Health Check | http://localhost:8000/health |

### Default Credentials

Dev-only, created by `seed_all()` in `backend/app/bootstrap_data.py` when
`RUN_DEMO_SEED_ON_STARTUP=true`. Production must (and does) run with this
flag `false` -- these accounts do not exist on the live site.

| Role | Email | Password |
|------|-------|----------|
| Super Admin | admin@fraudsense.com | admin123 |
| Analyst | analyst@fraudsense.com | analyst123 |

---

## Project Structure

```
FraudSense_ZM/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app entry point
│   │   ├── config.py            # Environment configuration
│   │   ├── database.py          # Async SQLAlchemy setup
│   │   ├── models/              # SQLAlchemy ORM models
│   │   │   ├── user.py
│   │   │   ├── tenant.py
│   │   │   ├── transaction.py
│   │   │   ├── alert.py
│   │   │   ├── case.py
│   │   │   ├── entity.py
│   │   │   └── audit.py
│   │   ├── schemas/             # Pydantic request/response schemas
│   │   ├── api/v1/              # REST API endpoints
│   │   │   ├── auth.py          # JWT authentication
│   │   │   ├── transactions.py  # Scoring endpoints
│   │   │   ├── alerts.py        # Alert management
│   │   │   ├── cases.py         # Case management
│   │   │   ├── dashboard.py     # Analytics endpoints
│   │   │   ├── entities.py      # Entity intelligence
│   │   │   ├── models.py        # ML model management
│   │   │   └── websocket_routes.py
│   │   ├── ml/                  # Machine learning engine
│   │   │   ├── fraud_classifier.py    # XGBoost classifier
│   │   │   ├── anomaly_detector.py    # Isolation Forest
│   │   │   ├── velocity_engine.py     # Redis-based rules
│   │   │   ├── behavioral_model.py    # Account takeover detection
│   │   │   ├── graph_analyzer.py      # Fraud ring detection
│   │   │   ├── feature_engineering.py
│   │   │   └── model_manager.py
│   │   ├── services/            # Business logic
│   │   │   ├── fraud_scoring.py       # Score aggregation
│   │   │   ├── alert_service.py       # Alert creation
│   │   │   └── entity_resolution.py   # Entity graph building
│   │   └── core/
│   │       ├── security.py      # JWT + bcrypt
│   │       ├── auth.py          # Auth dependencies
│   │       └── websocket.py     # WS connection manager
│   ├── migrations/              # Alembic migrations
│   ├── scripts/
│   │   ├── entrypoint.sh        # Docker startup script
│   │   ├── train_models.py      # ML training on synthetic data
│   │   └── seed_data.py         # Database seeding
│   └── tests/
│       ├── unit/                # Unit tests
│       ├── integration/         # Integration tests (SQLite in-memory)
│       └── load/                # Locust load tests
├── frontend/
│   └── src/
│       ├── pages/               # Route-level components
│       ├── components/          # Shared UI components
│       ├── services/            # API + WebSocket clients
│       ├── context/             # Auth context
│       └── types/               # TypeScript types
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## API Reference

### Authentication
```
POST /api/v1/auth/register    - Create user account
POST /api/v1/auth/login       - Login (returns JWT)
GET  /api/v1/auth/me          - Current user profile
```

### Transaction Scoring
```
POST /api/v1/transactions/score   - Real-time fraud score (< 100ms)
POST /api/v1/transactions/batch   - Bulk transaction scoring
GET  /api/v1/transactions         - List scored transactions
GET  /api/v1/transactions/{id}    - Get single transaction
```

**Score request:**
```json
{
  "amount": 5000.00,
  "currency": "ZMW",
  "sender_account": "0977123456",
  "receiver_account": "0966789012",
  "payment_method": "mobile_money",
  "provider": "mtn",
  "merchant_category": "mobile_money_transfer",
  "ip_address": "196.11.12.13",
  "device_fingerprint": "dev_abc123",
  "location_country": "ZM",
  "location_city": "Lusaka",
  "is_vpn": false
}
```

**Score response:**
```json
{
  "transaction_id": "uuid",
  "fraud_score": 0.8234,
  "anomaly_score": 0.6712,
  "velocity_score": 0.9000,
  "risk_level": "high",
  "fraud_reasons": ["Velocity breach: 6 transactions in 2 minutes"],
  "processing_time_ms": 47,
  "recommended_action": "REVIEW - Hold transaction, alert analyst"
}
```

### Alerts
```
GET  /api/v1/alerts              - List alerts (filterable)
GET  /api/v1/alerts/{id}         - Get alert detail
POST /api/v1/alerts/{id}/resolve - Resolve alert (fraud/false positive)
GET  /api/v1/alerts/stats/summary
```

### Cases
```
POST  /api/v1/cases              - Create investigation case
GET   /api/v1/cases              - List cases
GET   /api/v1/cases/{id}         - Case detail with notes
PATCH /api/v1/cases/{id}         - Update case status/priority
POST  /api/v1/cases/{id}/notes   - Add investigation note
```

### Dashboard
```
GET /api/v1/dashboard/overview         - KPI summary
GET /api/v1/dashboard/fraud-trend      - Time-series fraud data
GET /api/v1/dashboard/risk-distribution
GET /api/v1/dashboard/top-merchants
GET /api/v1/dashboard/recent-activity
```

### ML Models
```
GET  /api/v1/models/performance        - Model metrics + feature importance
POST /api/v1/models/retrain            - Trigger background retraining
GET  /api/v1/models/feature-importance
```

### WebSocket
```
WS /ws/transactions/live?room=global   - Real-time transaction feed
```

---

## ML Models

| Model | Algorithm | Purpose |
|-------|-----------|---------|
| Fraud Classifier | XGBoost (300 trees) | Binary fraud classification |
| Anomaly Detector | Isolation Forest | Unsupervised outlier detection |
| Behavioral Model | Elliptic Envelope | Account takeover via pattern deviation |
| Velocity Engine | Redis sliding windows | Rule-based velocity checks |
| Graph Analyzer | NetworkX + centrality | Fraud ring detection |

**Scoring formula:**
```
final_score = classifier × 0.45
            + anomaly × 0.20
            + velocity × 0.20
            + behavioral × 0.10
            + graph × 0.05
```

**Risk levels:**
- CRITICAL: ≥ 85% → Block immediately
- HIGH: ≥ 75% → Hold for analyst review
- MEDIUM: ≥ 45% → Approve with monitoring
- LOW: < 45% → Normal approval

---

## Running Tests

```bash
# Unit + integration tests
docker-compose exec backend pytest tests/ -v --cov=app

# Load tests (requires Locust)
cd backend
pip install locust
locust -f tests/load/locustfile.py --host http://localhost:8000
```

---

## Security

- JWT HS256 tokens with configurable expiry
- bcrypt password hashing (12 rounds)
- RBAC: super_admin → admin → analyst → viewer → client
- Full audit logging of all API actions
- PII masking in transaction display (account numbers truncated)
- TLS termination at Nginx layer
- Environment-based secrets (never hardcoded)

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | postgresql+asyncpg://... | Async PostgreSQL URL |
| `REDIS_URL` | redis://:password@redis:6379/0 | Redis connection |

| `SECRET_KEY` | (required) | JWT signing key - change in production! |
| `timestamp` | (optional) | Unix timestamp of the transaction for ML feature extraction |
| `FRAUD_SCORE_THRESHOLD_HIGH` | 0.75 | Score above which creates alert |
| `FRAUD_SCORE_THRESHOLD_MEDIUM` | 0.45 | Score for medium risk |
| `VELOCITY_WINDOW_SECONDS` | 120 | Velocity check window |
| `VELOCITY_MAX_TRANSACTIONS` | 5 | Max allowed in window |

---

## Roadmap (Phase 2+)

- [ ] ClickHouse integration for analytics queries
- [ ] PyTorch GNN (full PyTorch Geometric) for deep fraud ring detection
- [ ] Mobile money provider API integrations (MTN MOMO, Airtel Money, Zamtel Kwacha)
- [ ] Bank API integrations (Zanaco, FNB, Stanbic)
- [ ] PDF report generation
- [ ] Multi-tenant client portal
- [ ] Webhook delivery system for real-time client alerts
- [ ] SOC2 audit logging export
- [ ] GDPR data erasure endpoints

---

Built for Zambia and Africa. Securing financial transactions from Lusaka to Lagos.
