# Dependency Map

This document answers the practical question: "if I change X, what else moves?"

## Backend Dependency Chains

### Authentication chain

[backend/app/api/v1/auth.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/auth.py)
-> [backend/app/core/security.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/security.py)
-> [backend/app/core/auth.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/auth.py)
-> [backend/app/models/user.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/user.py)
-> [backend/app/schemas/user.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/schemas/user.py)

If you change:

- `User.role`: revisit auth guards, user schemas, frontend auth assumptions
- JWT payload shape: revisit `get_current_user` and any frontend logic expecting current user data

### Transaction scoring chain

[backend/app/api/v1/transactions.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/transactions.py)
-> [backend/app/services/community_intelligence.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/community_intelligence.py)
-> [backend/app/services/fraud_scoring.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/fraud_scoring.py)
-> [backend/app/ml/feature_engineering.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/feature_engineering.py)
-> [backend/app/ml/fraud_classifier.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/fraud_classifier.py)
-> [backend/app/ml/anomaly_detector.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/anomaly_detector.py)
-> [backend/app/ml/behavioral_model.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/behavioral_model.py)
-> [backend/app/ml/velocity_engine.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/velocity_engine.py)
-> [backend/app/ml/graph_analyzer.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/graph_analyzer.py)
-> [backend/app/services/alert_service.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/alert_service.py)
-> [backend/app/services/entity_resolution.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/entity_resolution.py)
-> [backend/app/core/websocket.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/websocket.py)

If you change:

- feature order or shape in `extract_features`: revisit training and prediction logic
- community boost behavior: revisit public scam-report impact and analyst expectations
- transaction model fields: revisit schemas, frontend transaction pages, dashboard summaries, alerts, entity resolution

### Community feature chain

[backend/app/api/v1/community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/community.py)
-> [backend/app/models/community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/community.py)
-> [backend/app/schemas/community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/schemas/community.py)
-> [backend/migrations/versions/0002_community_tables.py](/Users/banja/Desktop/FraudSense_ZM/backend/migrations/versions/0002_community_tables.py)
-> [backend/migrations/versions/0003_community_review_fields.py](/Users/banja/Desktop/FraudSense_ZM/backend/migrations/versions/0003_community_review_fields.py)
-> [backend/app/services/community_intelligence.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/community_intelligence.py)
-> [frontend/src/pages/Community.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Community.tsx)
-> [frontend/src/pages/CommunityOps.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/CommunityOps.tsx)
-> [frontend/src/services/api.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/services/api.ts)

If you change:

- report statuses: revisit public filtering, moderation UI, scoring integration
- API key tiers: revisit `TIER_LIMITS`, onboarding UI, ops UI
- phone normalization: revisit live transaction community matches

### Screenshot/OCR/retraining chain

[backend/app/api/v1/screenshots.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/screenshots.py)
-> [backend/app/models/screenshot_sample.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/screenshot_sample.py)
-> [backend/migrations/versions/0004_screenshot_samples.py](/Users/banja/Desktop/FraudSense_ZM/backend/migrations/versions/0004_screenshot_samples.py)
-> [backend/app/services/ocr_extractor.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/ocr_extractor.py)
-> [backend/app/services/auto_retrain.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/auto_retrain.py)
-> [backend/scripts/train_models.py](/Users/banja/Desktop/FraudSense_ZM/backend/scripts/train_models.py)
-> [backend/app/ml/model_manager.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/model_manager.py)

If you change:

- screenshot table fields: revisit OCR, annotation route, training query, migrations
- OCR extracted payload keys: revisit annotate UI or any future frontend integration
- retrain threshold: revisit operations expectations and performance impact

### Case analysis chain

[backend/app/api/v1/cases.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/cases.py)
-> [backend/app/models/case.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/case.py)
-> [backend/app/services/case_analysis.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/case_analysis.py)
-> [backend/app/models/alert.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/alert.py)
-> [backend/app/models/transaction.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/transaction.py)
-> [backend/app/models/community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/community.py)
-> [frontend/src/pages/Cases.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Cases.tsx)

If you change:

- fraud pattern labels or output structure: revisit `CaseAnalysisPanel`

## Frontend Dependency Chains

### Route shell chain

[frontend/src/App.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/App.tsx)
-> [frontend/src/context/AuthContext.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/context/AuthContext.tsx)
-> [frontend/src/components/Layout/Layout.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Layout/Layout.tsx)
-> [frontend/src/components/Layout/Sidebar.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Layout/Sidebar.tsx)
-> all page components

If you change:

- redirect target in `RequireAuth`: revisit public/private navigation assumptions
- route paths: revisit sidebar links and any deep links

### Frontend HTTP chain

[frontend/src/services/api.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/services/api.ts)
-> every page that loads backend data

If you change:

- 401 redirect behavior: revisit overall UX
- endpoint names or parameters: revisit all consuming pages

### Dashboard chain

[frontend/src/pages/Dashboard.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Dashboard.tsx)
-> [frontend/src/services/api.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/services/api.ts)
-> [frontend/src/services/websocket.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/services/websocket.ts)
-> [frontend/src/components/Common/StatCard.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Common/StatCard.tsx)
-> [frontend/src/components/Common/RiskBadge.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Common/RiskBadge.tsx)

### Community public chain

[frontend/src/pages/Community.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Community.tsx)
-> backend `/community/*`
-> local upload form state
-> business API signup flow

If you change:

- community endpoint shapes: revisit page-local interfaces and rendering
- marketing constants: mostly page-local impact only

### Community ops chain

[frontend/src/pages/CommunityOps.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/CommunityOps.tsx)
-> [frontend/src/services/api.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/services/api.ts)
-> [frontend/src/context/AuthContext.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/context/AuthContext.tsx)

If you change:

- role permissions in backend: revisit `canManageKeys`

## Tables To Features Map

- `users`: auth, users admin, audit ownership, case assignees
- `tenants`: organization context for users/transactions/alerts
- `transactions`: scoring, dashboard, alerts, cases, entities
- `alerts`: alerts page, dashboard open-alert counts, case analysis context
- `cases`: cases page and case analysis
- `case_notes`: case detail/history
- `entities`: entities page and network intelligence
- `entity_relationships`: entity relationship traversal
- `scam_reports`: public community DB, moderation, scoring boosts
- `business_api_keys`: community API monetization and usage tracking
- `screenshot_samples`: OCR workflow and training source

