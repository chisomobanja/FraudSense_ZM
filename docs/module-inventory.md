# Module Inventory

This document is a code-navigation index.

It lists the main source files, what each file owns, and the key symbols extracted from the current codebase.

## Backend App Inventory

### Research and evaluation scripts

- [backend/scripts/evaluate_model_bundle.py](/home/chisomo/Desktop/Projects/FraudSense_ZM/backend/scripts/evaluate_model_bundle.py)
  Shadow-mode bundle comparison and real-data evaluation for the fraud research lab

### Core runtime

- [config.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/config.py)
  Owns `Settings` and global `settings`

- [database.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/database.py)
  Owns `engine`, `AsyncSessionLocal`, `Base`, and `get_db`

- [main.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/main.py)
  Owns `lifespan`, FastAPI `app`, `health`, and `global_exception_handler`

### API routers

- [api/v1/auth.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/auth.py)
  `login`, `get_me`

- [api/v1/transactions.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/transactions.py)
  `score_single_transaction`, `batch_score`, `list_transactions`, `get_transaction`

- [api/v1/alerts.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/alerts.py)
  `list_alerts`, `get_alert`, `resolve_alert`, `alert_stats`

- [api/v1/cases.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/cases.py)
  `_generate_case_number`, `create_case`, `case_stats`, `list_cases`, `get_case`, `update_case`, `add_note`, `analyse_case`

- [api/v1/dashboard.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/dashboard.py)
  `overview`, `fraud_trend`, `risk_distribution`, `top_merchants`, `recent_activity`

- [api/v1/entities.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/entities.py)
  `list_entities`, `get_entity`, `get_entity_network`, `get_entity_relationships`

- [api/v1/models.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/models.py)
  `get_model_performance`, `_retrain_task`, `trigger_retrain`, `feature_importance`,
  `get_drift_status`, `check_drift`, `get_ab_testing_status`, `set_ab_test_challenger`,
  `evaluate_ab_test`, `list_model_versions`, `get_gitattributes`

- [api/v1/community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/community.py)
  `_hash_key`, `_normalize_phone`, `_compute_confidence`, `_resolve_api_key`, `community_stats`, `list_reports`, `submit_report`, `upload_evidence`, `upvote_report`, `lookup_phone`, `moderation_stats`, `list_reports_for_moderation`, `review_report`, `create_api_key`, `my_key_usage`, `list_api_keys`, `update_api_key`

- [api/v1/screenshots.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/screenshots.py)
  `upload_screenshot`, `list_pending_screenshots`, `screenshot_stats`, `get_screenshot`, `annotate_screenshot`, `reject_screenshot`, `_get_or_404`

- [api/v1/users.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/users.py)
  `create_user`, `list_users`, `get_user`, `update_user`

- [api/v1/websocket_routes.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/websocket_routes.py)
  `live_transactions`

### Security helpers

- [core/security.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/security.py)
  `hash_password`, `verify_password`, `create_access_token`, `decode_access_token`

- [core/auth.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/auth.py)
  `get_current_user`, `require_roles`, `require_admin`, `require_analyst`

- [core/websocket.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/websocket.py)
  `ConnectionManager`

### ML modules

- [ml/feature_engineering.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/feature_engineering.py)
  `extract_features`, `build_dataframe`

- [ml/fraud_classifier.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/fraud_classifier.py)
  `FraudClassifier`

- [ml/anomaly_detector.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/anomaly_detector.py)
  `AnomalyDetector`

- [ml/behavioral_model.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/behavioral_model.py)
  `BehavioralModel`

- [ml/graph_analyzer.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/graph_analyzer.py)
  `GraphAnalyzer`

- [ml/velocity_engine.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/velocity_engine.py)
  `get_redis`, `VelocityEngine`

- [ml/model_manager.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/model_manager.py)
  `ModelManager`

- [ml/drift_detector.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/drift_detector.py)
  `DriftDetector`, `DriftResult` — data drift monitoring (PSI, feature distribution, fraud rate drift)

- [ml/ab_testing.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/ab_testing.py)
  `ABTestingService`, `ABTestConfig`, `ABTestResult` — A/B model rollout with auto-promote/rollback

- [ml/model_versioning.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/model_versioning.py)
  `snapshot_current_models`, `restore_from_snapshot`, `list_versions`, `get_version_tag`, `generate_gitattributes`

### ORM models

- [models/user.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/user.py)
  `UserRole`, `User`

- [models/tenant.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/tenant.py)
  `Tenant`

- [models/transaction.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/transaction.py)
  `TransactionStatus`, `RiskLevel`, `Transaction`

- [models/alert.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/alert.py)
  `AlertStatus`, `AlertType`, `Alert`

- [models/case.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/case.py)
  `CaseStatus`, `CasePriority`, `Case`, `CaseNote`

- [models/entity.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/entity.py)
  `EntityType`, `Entity`, `EntityRelationship`

- [models/community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/community.py)
  `ReportCategory`, `ReportStatus`, `ApiKeyTier`, `ScamReport`, `BusinessApiKey`

- [models/screenshot_sample.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/screenshot_sample.py)
  `ScreenshotStatus`, `ScreenshotSample`

- [models/audit.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/audit.py)
  `AuditLog`

### Schemas

- [schemas/transaction.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/schemas/transaction.py)
  `TransactionCreate`, `TransactionScore`, `TransactionRead`, `BatchScoreRequest`, `BatchScoreResponse`

- [schemas/alert.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/schemas/alert.py)
  `AlertRead`, `AlertResolve`

- [schemas/case.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/schemas/case.py)
  `CaseCreate`, `CaseUpdate`, `CaseNoteCreate`, `CaseNoteRead`, `CaseRead`

- [schemas/entity.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/schemas/entity.py)
  `EntityRead`, `EntityRelationshipRead`, `EntityGraph`

- [schemas/community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/schemas/community.py)
  `ScamReportCreate`, `ScamReportRead`, `ScamReportModerationRead`, `PhoneLookupResult`, `ApiKeyCreate`, `ApiKeyRead`, `ApiKeyCreateResponse`, `ScamReportReviewUpdate`, `ApiKeyUpdate`

- [schemas/user.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/schemas/user.py)
  `UserCreate`, `UserRead`, `UserUpdate`, `LoginRequest`, `Token`, `TokenData`

### Services

- [services/fraud_scoring.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/fraud_scoring.py)
  `_compute_risk_level`, `_recommended_action`, `score_transaction`

- [services/alert_service.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/alert_service.py)
  `_priority_from_score`, `_alert_type_from_reasons`, `create_fraud_alert`

- [services/entity_resolution.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/entity_resolution.py)
  `upsert_entity`, `link_entities`, `resolve_transaction_entities`

- [services/community_intelligence.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/community_intelligence.py)
  `_canonical_forms`, `check_community_reports`, `export_reports_for_training`

- [services/case_analysis.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/case_analysis.py)
  `analyse_case`

- [services/ocr_extractor.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/ocr_extractor.py)
  `_preprocess_image`, `_detect_provider`, `_extract_amounts`, `_extract_phones`, `_extract_city`, `_compute_confidence`, `extract_from_image`, `_empty_fields`

- [services/auto_retrain.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/auto_retrain.py)
  `maybe_trigger_retrain`, `_run_retrain_subprocess`

## Frontend Inventory

### App shell

- [App.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/App.tsx)
  `RequireAuth`, `AppRoutes`

- [context/AuthContext.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/context/AuthContext.tsx)
  `AuthContextValue`, `AuthProvider`, `useAuth`

### Shared frontend services

- [services/api.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/services/api.ts)
  `authApi`, `transactionsApi`, `alertsApi`, `casesApi`, `dashboardApi`, `modelsApi`, `entitiesApi`, `usersApi`, `communityApi`, `screenshotsApi`

- [services/websocket.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/services/websocket.ts)
  `MessageHandler`, `wsService`

### Shared UI and pages

- Common UI: `RiskBadge`, `ScoreBar`, `Spinner`, `PageLoader`, `StatCard`
- Layout UI: `Header`, `Layout`, `Sidebar`, `TopNav`, `PublicNav`
- Public UI: `HeroSection`
- Pages: `Login`, `Dashboard`, `Transactions`, `Alerts`, `Cases`, `Entities`, `Models`, `Users`, `Research`, `Community`, `CommunityOps`

### Type definitions

- [types/index.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/types/index.ts)
  risk/status union types plus interfaces for user, transaction, alert, case, dashboard, community, and API key data
