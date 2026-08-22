# Data And API

## Core Data Model

### users

Defined by [user.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/user.py).

Purpose:

- Human operators and client users

### tenants

Defined by [tenant.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/tenant.py).

Purpose:

- Customer or organizational boundary

### transactions

Defined by [transaction.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/transaction.py).

Purpose:

- Canonical scored transaction record

### alerts

Defined by [alert.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/alert.py).

Purpose:

- Operational risk events

### cases and case_notes

Defined by [case.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/case.py).

Purpose:

- Investigation workflows and analyst notes

### entities and entity_relationships

Defined by [entity.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/entity.py).

Purpose:

- Persistent intelligence graph spanning phone numbers, accounts, devices, IPs, people, merchants, and organizations

### scam_reports

Defined by [community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/community.py).

Purpose:

- Community-submitted phone-number fraud intelligence

### business_api_keys

Defined by [community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/community.py).

Purpose:

- Access control and usage tracking for business community-lookup API consumers

### screenshot_samples

Defined by [screenshot_sample.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/models/screenshot_sample.py) and [0004_screenshot_samples.py](/Users/banja/Desktop/FraudSense_ZM/backend/migrations/versions/0004_screenshot_samples.py).

Purpose:

- OCR intake records
- Manual annotation/training dataset
- Retraining trigger source

## API Surface Summary

Base prefix:

- `/api/v1`

### Auth

- `POST /auth/login`
- `GET /auth/me`

### Transactions

- `POST /transactions/score`
- `POST /transactions/batch`
- `GET /transactions`
- `GET /transactions/{transaction_id}`

### Alerts

- `GET /alerts`
- `GET /alerts/{id}`
- `POST /alerts/{id}/resolve`
- `GET /alerts/stats/summary`

### Cases

- `POST /cases`
- `GET /cases`
- `GET /cases/{id}`
- `PATCH /cases/{id}`
- `POST /cases/{id}/notes`
- `POST /cases/{id}/analyse`

### Dashboard

- `GET /dashboard/overview`
- `GET /dashboard/fraud-trend`
- `GET /dashboard/risk-distribution`
- `GET /dashboard/top-merchants`
- `GET /dashboard/recent-activity`

### Entities

- `GET /entities`
- `GET /entities/{id}`
- `GET /entities/{id}/network`
- `GET /entities/{id}/relationships`

### Models

- `GET /models/performance`
- `POST /models/retrain`
- `GET /models/feature-importance`

### Users

- `POST /users`
- `GET /users`
- `GET /users/{id}`
- `PATCH /users/{id}`

### Community public routes

- `GET /community/stats`
- `GET /community/reports`
- `POST /community/reports`
- `POST /community/reports/{report_id}/upload`
- `POST /community/reports/{report_id}/upvote`
- `GET /community/lookup/{phone_number}`
- `POST /community/keys`
- `GET /community/keys/me`

### Community moderation routes

- `GET /community/moderation/stats`
- `GET /community/moderation/reports`
- `PATCH /community/moderation/reports/{report_id}`
- `GET /community/moderation/keys`
- `PATCH /community/moderation/keys/{key_id}`

### Screenshot routes

- `POST /screenshots/upload`
- `GET /screenshots/pending`
- `GET /screenshots/stats`
- `GET /screenshots/{id}`
- `POST /screenshots/{id}/annotate`
- `POST /screenshots/{id}/reject`

### WebSocket

- `WS /ws/transactions/live?room=global`

## Route-to-Model Dependencies

### Transaction scoring routes

Depend on:

- `Transaction`
- `Alert`
- `Entity`
- `EntityRelationship`
- `ScamReport`

### Community routes

Depend on:

- `ScamReport`
- `BusinessApiKey`

### Screenshot routes

Depend on:

- `ScreenshotSample`

### Case routes

Depend on:

- `Case`
- `CaseNote`
- `Alert`
- `Transaction`
- `ScamReport`

## Training Data Relationship

Current model training script: [train_models.py](/Users/banja/Desktop/FraudSense_ZM/backend/scripts/train_models.py)

Training source:

- `screenshot_samples` where:
  - `status = annotated`
  - transaction fields are present
  - `is_fraud` is not null

This means:

- Community reports influence live scoring
- Screenshot annotations influence retraining
- These are different data channels with different trust/use semantics

## Offline Evaluation Workflow

For research-lab bundle evaluation on CSV or TSV data, use:

- [backend/scripts/evaluate_model_bundle.py](/home/chisomo/Desktop/Projects/FraudSense_ZM/backend/scripts/evaluate_model_bundle.py)

This workflow is outside the REST API and is intended for:

- shadow testing on real transaction exports
- bundle-to-bundle comparison
- measuring precision/recall when labels are available
- generating analyst review packs from top scored rows
