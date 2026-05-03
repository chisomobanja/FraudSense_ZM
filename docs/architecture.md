# Architecture

## System Shape

FraudSense is a monorepo with one backend service and one frontend application.

Core layout:

- `backend/`: FastAPI application, SQLAlchemy models, ML/rule engines, scripts, tests, and Alembic migrations
- `frontend/`: React + Vite single-page application for both public and authenticated experiences
- `docker-compose.yml`: local orchestration for Postgres, Redis, backend, and frontend

## Runtime Components

### Backend

The backend entry point is [main.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/main.py).

Responsibilities:

- Create the FastAPI app
- Configure CORS
- Load models during lifespan startup
- Create upload folders
- Register API routers
- Mount `/uploads`
- Expose `/health`
- Provide a global exception handler

### Frontend

The frontend entry point is [main.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/main.tsx), which mounts [App.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/App.tsx).

Responsibilities:

- Client-side routing
- Session persistence via local storage
- Render public page at `/community`
- Render authenticated operations UI under `/`

### Database

PostgreSQL stores:

- Users and tenants
- Transactions
- Alerts
- Cases and notes
- Entities and relationships
- Community scam reports and API keys
- Screenshot annotation samples

### Redis

Redis is used by [velocity_engine.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/velocity_engine.py) to maintain rolling counters for transaction-velocity checks.

### ML Model Files

Model artifacts and metrics are stored in `/app/ml_models` inside the backend container.

## Startup Lifecycle

Backend startup is defined by [entrypoint.sh](/Users/banja/Desktop/FraudSense_ZM/backend/scripts/entrypoint.sh):

1. Run `alembic upgrade head`
2. Run `python scripts/train_models.py`
3. Run `python scripts/seed_data.py`
4. Start `uvicorn app.main:app`

## Primary Execution Flows

### Transaction Scoring Flow

Primary route: [transactions.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/transactions.py)

Flow:

1. Authenticated caller submits a transaction
2. Backend checks community scam reports against sender/receiver
3. Backend runs scoring through [fraud_scoring.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/fraud_scoring.py)
4. Score combines classifier, anomaly, velocity, behavioral, graph, and optional community boost
5. Transaction row is saved
6. Entity resolution updates graph entities/relationships
7. High-risk transactions create alerts
8. WebSocket event broadcasts the scored result

### Community Intelligence Flow

Primary routes:

- [community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/community.py)
- [Community.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Community.tsx)
- [CommunityOps.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/CommunityOps.tsx)

Flow:

1. Public user submits a scam report
2. Evidence files can be uploaded and stored under `/uploads`
3. Report stays `pending` until reviewed
4. Analysts/admins review and mark it `verified` or `rejected`
5. Only verified reports are visible publicly
6. Verified reports influence real-time transaction scoring via community boosts

### Screenshot Annotation and Retraining Flow

Primary route: [screenshots.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/screenshots.py)

Flow:

1. Logged-in user uploads a transaction screenshot
2. OCR extraction runs through [ocr_extractor.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/ocr_extractor.py)
3. OCR text and confidence are stored in `screenshot_samples`
4. Analyst/admin confirms or rejects the sample
5. Confirmed samples become training data
6. Every N annotations can trigger [auto_retrain.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/auto_retrain.py)
7. [train_models.py](/Users/banja/Desktop/FraudSense_ZM/backend/scripts/train_models.py) retrains from annotated screenshot samples

### Case Analysis Flow

Primary route: [cases.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/cases.py)

Flow:

1. Analyst creates or opens a case
2. Alerts and transactions tied to that case provide context
3. [case_analysis.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/case_analysis.py) derives a fraud pattern, confidence, indicators, network notes, action recommendation, and SAR-style narrative

## Authorization Model

Authorization is role-based using JWT bearer tokens.

Roles defined in [user.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/user.py):

- `super_admin`
- `admin`
- `analyst`
- `viewer`
- `client`

Main auth helpers in [auth.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/auth.py):

- `get_current_user`
- `require_roles`
- `require_admin`
- `require_analyst`

## Storage Locations

- Community evidence: `/app/uploads`
- Screenshot uploads: `/app/uploads/screenshots`
- ML artifacts: `/app/ml_models`

