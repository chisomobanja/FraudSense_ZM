# Backend

## Package Overview

The backend lives in [backend/app](/Users/banja/Desktop/FraudSense_ZM/backend/app).

Main directories:

- `api/v1/`: HTTP routes
- `core/`: security and auth support
- `ml/`: model and rule engines
- `models/`: SQLAlchemy ORM definitions
- `schemas/`: Pydantic request/response models
- `services/`: feature/business logic

## Configuration and Environment

Defined in [config.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/config.py).

Important settings:

- `APP_NAME`
- `VERSION`
- `ENVIRONMENT`
- `DATABASE_URL`
- `DATABASE_SYNC_URL`
- `REDIS_URL`
- `SECRET_KEY`
- `ALGORITHM`
- `ACCESS_TOKEN_EXPIRE_MINUTES`
- `CORS_ORIGINS`
- `ML_MODELS_PATH`
- `FRAUD_SCORE_THRESHOLD_HIGH`
- `FRAUD_SCORE_THRESHOLD_MEDIUM`
- `VELOCITY_WINDOW_SECONDS`
- `VELOCITY_MAX_TRANSACTIONS`

## Database Lifecycle

Defined in [database.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/database.py).

Key objects:

- `engine`
- `AsyncSessionLocal`
- `Base`
- `get_db()`

Behavior:

- Route handlers typically receive `db: AsyncSession = Depends(get_db)`
- `get_db()` commits automatically after the dependency scope unless an exception occurs

## Security and Auth

### [security.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/security.py)

Functions:

- `hash_password(password)`
- `verify_password(plain_password, hashed_password)`
- `create_access_token(data, expires_delta=None)`
- `decode_access_token(token)`

### [auth.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/auth.py)

Functions:

- `get_current_user`
- `require_roles`
- `require_admin`
- `require_analyst`

## API Routers

- [auth.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/auth.py): login and current-user lookup
- [transactions.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/transactions.py): transaction scoring and retrieval
- [alerts.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/alerts.py): alert queue and resolution
- [cases.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/cases.py): case workflow, notes, and analysis
- [dashboard.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/dashboard.py): dashboard KPIs and charts
- [entities.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/entities.py): entity intelligence
- [models.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/models.py): model metrics and retraining
- [community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/community.py): public scam DB, moderation, and API keys
- [screenshots.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/screenshots.py): screenshot OCR and annotation
- [users.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/users.py): user management
- [websocket_routes.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/websocket_routes.py): live transaction stream

## ORM Models

Defined in:

- [user.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/user.py)
- [tenant.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/tenant.py)
- [transaction.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/transaction.py)
- [alert.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/alert.py)
- [case.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/case.py)
- [entity.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/entity.py)
- [community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/community.py)
- [screenshot_sample.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/screenshot_sample.py)
- [audit.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/audit.py)

## Services

### [fraud_scoring.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/fraud_scoring.py)

Core scoring orchestrator.

Functions:

- `_compute_risk_level`
- `_recommended_action`
- `score_transaction`

### [alert_service.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/alert_service.py)

Functions:

- `_priority_from_score`
- `_alert_type_from_reasons`
- `create_fraud_alert`

### [entity_resolution.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/entity_resolution.py)

Functions:

- `upsert_entity`
- `link_entities`
- `resolve_transaction_entities`

### [community_intelligence.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/community_intelligence.py)

Functions:

- `_canonical_forms`
- `check_community_reports`
- `export_reports_for_training`

### [case_analysis.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/case_analysis.py)

Functions:

- `analyse_case`

### [ocr_extractor.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/ocr_extractor.py)

Functions:

- `_preprocess_image`
- `_detect_provider`
- `_extract_amounts`
- `_extract_phones`
- `_extract_city`
- `_compute_confidence`
- `extract_from_image`
- `_empty_fields`

### [auto_retrain.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/auto_retrain.py)

Functions:

- `maybe_trigger_retrain`
- `_run_retrain_subprocess`

## ML Modules

Defined in:

- [feature_engineering.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/feature_engineering.py)
- [fraud_classifier.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/fraud_classifier.py)
- [anomaly_detector.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/anomaly_detector.py)
- [behavioral_model.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/behavioral_model.py)
- [graph_analyzer.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/graph_analyzer.py)
- [velocity_engine.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/velocity_engine.py)
- [model_manager.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/model_manager.py)

## Scripts and Migrations

- [entrypoint.sh](/Users/banja/Desktop/FraudSense_ZM/backend/scripts/entrypoint.sh)
- [train_models.py](/Users/banja/Desktop/FraudSense_ZM/backend/scripts/train_models.py)
- [seed_data.py](/Users/banja/Desktop/FraudSense_ZM/backend/scripts/seed_data.py)
- [0001_initial_schema.py](/Users/banja/Desktop/FraudSense_ZM/backend/migrations/versions/0001_initial_schema.py)
- [0002_community_tables.py](/Users/banja/Desktop/FraudSense_ZM/backend/migrations/versions/0002_community_tables.py)
- [0003_community_review_fields.py](/Users/banja/Desktop/FraudSense_ZM/backend/migrations/versions/0003_community_review_fields.py)
- [0004_screenshot_samples.py](/Users/banja/Desktop/FraudSense_ZM/backend/migrations/versions/0004_screenshot_samples.py)

