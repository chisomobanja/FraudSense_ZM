# Code Atlas

This document goes deeper than the overview docs. It is a practical reading guide for the code itself.

It focuses on:

- What each important file is for
- The major symbols in that file
- What key functions do internally
- Which local variables matter in the more complex functions
- What each file depends on
- What side effects each file produces

## Backend Deep Atlas

### [backend/app/main.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/main.py)

Purpose:

- Build the FastAPI app and compose the backend runtime

Key symbols:

- `logger`
- `lifespan(app)`
- `app`
- `health()`
- `global_exception_handler(request, exc)`

Important local behavior:

- `lifespan` creates `/app/uploads` and `/app/uploads/screenshots`
- `lifespan` calls `model_manager.load_all()`
- `API_PREFIX` is `/api/v1` and is reused to register most routers

Depends on:

- [config.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/config.py)
- [model_manager.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/ml/model_manager.py)
- all route modules imported into the file

Side effects:

- Registers all backend HTTP routes
- Registers static file serving for uploads
- Loads ML models during startup

### [backend/app/database.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/database.py)

Purpose:

- Centralize database engine/session creation and the shared SQLAlchemy base

Key symbols:

- `engine`
- `AsyncSessionLocal`
- `Base`
- `get_db()`

Important local behavior inside `get_db()`:

- `session` is opened from `AsyncSessionLocal`
- `yield session` hands the session to route dependencies
- successful requests auto-commit
- exceptions trigger rollback
- session is always closed in `finally`

Design consequence:

- Many route handlers do not need to call `commit()`, though some still do explicitly

### [backend/app/core/security.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/security.py)

Purpose:

- Password hashing and JWT creation/parsing

Key symbols:

- `pwd_context`
- `hash_password`
- `verify_password`
- `create_access_token`
- `decode_access_token`

Important locals in `create_access_token`:

- `to_encode`: copy of incoming token payload
- `expire`: computed expiry timestamp

### [backend/app/core/auth.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/auth.py)

Purpose:

- Translate bearer tokens into current user objects
- Gate routes by role

Key symbols:

- `bearer_scheme`
- `get_current_user`
- `require_roles`
- `require_admin`
- `require_analyst`

Important locals in `get_current_user`:

- `credentials_exception`: shared 401 response
- `payload`: decoded JWT payload
- `user_id`: extracted from `payload["sub"]`
- `result`: SQLAlchemy query result
- `user`: resolved user row

Behavior note:

- An inactive user is treated like an invalid token

### [backend/app/api/v1/transactions.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/transactions.py)

Purpose:

- Main fraud-scoring API

Functions:

- `score_single_transaction`
- `batch_score`
- `list_transactions`
- `get_transaction`

#### `score_single_transaction`

Inputs:

- `payload`: `TransactionCreate`
- `db`
- `current_user`

Important locals:

- `tx_data`: payload converted to plain dict
- `community_flags`: output of `check_community_reports`
- `scoring`: output of `score_transaction`
- `transaction`: ORM row written to DB
- `alert`: optional alert created for high-risk transactions

Internal flow:

1. Convert request to dict
2. Check sender and receiver against verified community reports
3. Save those flags under `_community_flags`
4. Run the ensemble scoring service
5. Build a `Transaction` ORM object
6. Flush the transaction to get an ID
7. Resolve entities/relationships
8. Maybe create alert
9. Commit
10. Broadcast live event over WebSocket
11. Return API response schema

Dependencies:

- [community_intelligence.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/community_intelligence.py)
- [fraud_scoring.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/fraud_scoring.py)
- [alert_service.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/alert_service.py)
- [entity_resolution.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/entity_resolution.py)
- [websocket.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/core/websocket.py)

Side effects:

- Writes transaction row
- Writes entity rows and links
- Writes alert row if risky
- Emits WebSocket event

#### `batch_score`

Important locals:

- `start`: start timestamp for batch timing
- `results`: accumulated API response objects
- `high_risk_count`: number of risky transactions in the batch

Difference from single scoring:

- Does not broadcast each scored transaction
- Loops transaction-by-transaction and commits once at the end

### [backend/app/services/fraud_scoring.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/fraud_scoring.py)

Purpose:

- Combine all fraud signals into one final fraud score and recommendation

Functions:

- `_compute_risk_level`
- `_recommended_action`
- `score_transaction`

#### `score_transaction`

Important locals:

- `start`: processing timer start
- `features`: numeric feature vector from `extract_features`
- `classifier_score`, `classifier_reasons`
- `anomaly_score`
- `behavioral_score`
- `velocity_score`, `velocity_reasons`
- `graph_score`, `graph_reasons`
- `combined_score`
- `community_flags`
- `community_reasons`
- `all_reasons`
- `risk_level`
- `processing_time`

Core formula:

- classifier 45%
- anomaly 20%
- velocity 20%
- behavioral 10%
- graph 5%

Special behavior:

- If `_community_flags` says a number is flagged, the function applies:
  - a score boost
  - a minimum floor

Then it:

- builds a reasons list
- computes risk level
- adds the transaction into the in-memory graph analyzer
- returns all score components plus final recommendation

### [backend/app/services/community_intelligence.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/community_intelligence.py)

Purpose:

- Translate public scam reports into live transaction intelligence

Key constants:

- `VERIFIED_MATCH_BOOST`
- `VERIFIED_MATCH_FLOOR`
- `CATEGORY_LABELS`

Functions:

- `_canonical_forms`
- `check_community_reports`
- `export_reports_for_training`

#### `_canonical_forms(number)`

Purpose:

- Normalize Zambian numbers into both local and international variants

Important locals:

- `n`: cleaned number string

Example output shape:

- `["0977123456", "+260977123456"]`

#### `check_community_reports(db, sender_account, receiver_account)`

Important locals:

- `raw_accounts`: raw sender/receiver labels
- `account_forms`: canonicalized number forms for each side
- `all_forms`: flattened candidate list for DB lookup
- `reports`: verified matching scam reports
- `categories`: distinct matched categories
- `reasons`: human-readable risk reasons

Return contract:

- `is_flagged`
- `boost`
- `floor`
- `reasons`
- `categories`
- `report_count`

### [backend/app/services/entity_resolution.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/entity_resolution.py)

Purpose:

- Keep the entity graph aligned with transaction activity

Functions:

- `upsert_entity`
- `link_entities`
- `resolve_transaction_entities`

#### `upsert_entity`

Important locals:

- `result`: DB query result
- `entity`: existing or newly created entity row

Behavior:

- If entity exists, increment `transaction_count`
- If it does not, create it

#### `resolve_transaction_entities`

Important locals:

- `sender_entity`
- `receiver_entity`
- `device`
- `ip`

Behavior:

- Create/update sender and receiver account entities
- Increase each side’s `total_volume`
- Link sender -> receiver as `transacts_with`
- Link sender -> device if fingerprint exists
- Link sender -> IP if IP exists

### [backend/app/services/alert_service.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/alert_service.py)

Purpose:

- Convert a risky transaction and scoring output into an alert row

Functions:

- `_priority_from_score`
- `_alert_type_from_reasons`
- `create_fraud_alert`

Important locals in `create_fraud_alert`:

- `alert_type`
- `title_map`
- `alert`

Behavior:

- Uses reasons text to infer alert type
- Writes descriptive metadata into `alert_metadata`

### [backend/app/api/v1/community.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/community.py)

Purpose:

- Operate the public scam database and internal moderation/API key workflows

Key constants:

- `TIER_LIMITS`
- `UPLOAD_DIR`
- `ALLOWED_MIME`
- `MAX_FILE_BYTES`

Key helpers:

- `_hash_key`
- `_normalize_phone`
- `_compute_confidence`
- `_resolve_api_key`

#### `_compute_confidence(reports)`

Important locals:

- `verified`: verified subset
- `upvote_sum`: total user trust votes
- `score`: bounded reputation/confidence value
- `risk`: mapped text risk level

#### `submit_report`

Important locals:

- `phone`: normalized phone number
- `report`: new `ScamReport`

Behavior:

- Creates pending report
- Initializes `evidence_urls` as empty list

#### `upload_evidence`

Important locals:

- `content`: uploaded bytes
- `ext`: file extension
- `filename`
- `filepath`
- `urls`: updated evidence URL array

Behavior:

- Validates MIME and size
- Stores file on disk
- Appends URL to report record

#### `lookup_phone`

Important locals:

- `phone`
- `reports`
- `verified`
- `confidence`
- `risk`
- `categories`

Behavior:

- Only returns verified reports publicly
- Optionally increments API key usage if key is present

### [backend/app/api/v1/screenshots.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/api/v1/screenshots.py)

Purpose:

- Accept screenshots, run OCR, and manage the annotation queue

Key constants:

- `SCREENSHOTS_DIR`
- `ALLOWED_EXTENSIONS`
- `MAX_FILE_SIZE_MB`

#### `upload_screenshot`

Important locals:

- `ext`: validated extension
- `content`: raw file bytes
- `size_mb`
- `filename`
- `file_path`
- `image_url`
- `ocr_result`
- `sample`

Behavior:

- Saves image first
- Runs OCR immediately
- Stores OCR text and confidence
- Returns extracted fields and whether manual review is needed

#### `annotate_screenshot`

Important locals:

- `sample`
- `required`: loop variable over required fields
- `annotated_count`
- `retrain_triggered`

Behavior:

- Rejects already annotated or rejected samples
- Validates required payload fields
- Persists structured transaction fields and `is_fraud`
- Marks status as `annotated`
- Counts annotated samples
- Maybe triggers background retraining

#### `reject_screenshot`

Important locals:

- `sample`
- `payload`

Behavior:

- Marks pending screenshot as rejected
- Optionally appends a rejection reason into `notes`

### [backend/app/services/ocr_extractor.py](/Users/banja/Desktop/FraudSense_ZM/backend/app/services/ocr_extractor.py)

Purpose:

- Turn screenshot pixels into structured candidate transaction data

Key constants:

- `_PHONE_RE`
- `_PHONE_CLEAN_RE`
- `_AMOUNT_RE`
- `_REF_RE`
- `_NAME_RE`
- `PROVIDER_SIGNATURES`
- `ZAMBIAN_CITIES`

Important functions:

- `_preprocess_image`
- `_detect_provider`
- `_extract_amounts`
- `_extract_phones`
- `_extract_city`
- `_compute_confidence`
- `extract_from_image`
- `_empty_fields`

#### `extract_from_image`

Important locals:

- `img`
- `raw_text`
- `provider`, `merchant_category`, `payment_method`
- `amounts`
- `phones`
- `city`
- `amount`
- `sender`
- `receiver`
- `names`
- `sender_name`
- `receiver_name`
- `extracted`
- `confidence`

Behavior:

- Gracefully degrades if Tesseract/Pillow are unavailable
- Uses heuristics instead of a learned OCR post-processor
- Returns both raw text and structured candidate fields

### [backend/scripts/train_models.py](/Users/banja/Desktop/FraudSense_ZM/backend/scripts/train_models.py)

Purpose:

- Retrain the model stack from real annotated screenshot data

Important globals:

- `MODEL_DIR`
- `CLASSIFIER_PATH`
- `ANOMALY_PATH`
- `BEHAVIORAL_PATH`
- `METRICS_PATH`
- `parser`
- `args`
- `ALL_EXIST`

Important locals:

- `db_url`
- `transactions`
- `labels`
- `rows`
- `n_total`
- `n_fraud`
- `n_legit`
- `fraud_rate`
- `feature_rows`
- `X`
- `y`
- `metrics`
- `anon_metrics`
- `all_metrics`

Behavior:

- Exits early if models already exist unless `--force`
- Queries `screenshot_samples`
- Builds transaction dicts from annotated screenshot rows
- Trains the classifier only if both classes exist
- Always trains anomaly and behavioral models
- Writes metrics JSON

## Frontend Deep Atlas

### [frontend/src/App.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/App.tsx)

Purpose:

- Define route tree and auth gate behavior

Key symbols:

- `RequireAuth`
- `AppRoutes`
- default export `App`

Important locals:

- `user`, `isLoading` inside `RequireAuth`
- `isAdmin` inside `AppRoutes`

Behavior:

- Unauthenticated users are redirected to `/community`
- Admin-only pages are conditionally mounted

### [frontend/src/context/AuthContext.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/context/AuthContext.tsx)

Purpose:

- Client-side auth/session state

Key symbols:

- `AuthContextValue`
- `AuthContext`
- `AuthProvider`
- `useAuth`

Important locals:

- `user`
- `token`
- `isLoading`
- `storedToken`
- `storedUser`
- `userData` in `login`

Behavior:

- Hydrates session from local storage
- Writes to local storage after successful login
- Clears local storage on logout

### [frontend/src/services/api.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/services/api.ts)

Purpose:

- Shared frontend HTTP client and endpoint wrappers

Key symbols:

- `BASE_URL`
- `api`
- request interceptor
- response interceptor
- endpoint groups for each product area

Important behavior:

- Attaches bearer token automatically
- On 401, clears session and redirects to `/community`

### [frontend/src/pages/Community.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Community.tsx)

Purpose:

- Public landing page and the main community intelligence product experience

Key constants:

- `BASE`
- local `api`
- `CATEGORIES`
- `TIERS`
- `PRODUCTS`
- `LIFECYCLE`
- `WHY_PILLARS`
- `AI_FEATURES`
- `INSTITUTIONS`

Key local components:

- `RiskBadge`
- `CategoryLabel`
- `Chip`
- `SectionLabel`

Important state variables inside `Community()`:

- `query`
- `result`
- `lookupLoading`
- `lookupError`
- `stats`
- `recentReports`
- `expandedReport`
- `showSubmit`
- `submitSuccess`
- `lastReportId`
- `submitting`
- `uploading`
- `uploadFile`
- `form`
- `showApiForm`
- `apiForm`
- `apiKeyResult`
- `keyCopied`
- `creatingKey`
- `activeLifecycle`

Important handlers:

- `handleLookup`
- `handleSubmit`
- `handleUpvote`
- `handleCreateKey`
- `copyKey`

Behavior:

- The page mixes marketing copy, product explanation, public lookup, report intake, and API self-serve onboarding in one large component

### [frontend/src/pages/CommunityOps.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/CommunityOps.tsx)

Purpose:

- Internal moderation and API-key operations page

Important locals:

- `user`
- `loading`
- `statusFilter`
- `reports`
- `stats`
- `keys`
- `reviewingId`
- `reviewNotes`
- `canManageKeys`

Important handlers:

- `loadData`
- `reviewReport`
- `toggleKey`

Behavior:

- Analysts can review reports
- Only admins can actively manage API key state

### [frontend/src/pages/Dashboard.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Dashboard.tsx)

Purpose:

- Main internal overview page

Important locals:

- `overview`
- `trend`
- `riskDist`
- `merchants`
- `recentActivity`
- `liveLog`
- `loading`
- `refreshing`

Important handlers:

- `fetchAll`

Behavior:

- Pulls data from multiple dashboard endpoints in parallel
- Subscribes to WebSocket events
- Refreshes automatically every 30 seconds

### [frontend/src/pages/Cases.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Cases.tsx)

Purpose:

- Internal case management plus case-analysis presentation

Important constants called out by the symbol scan:

- `PRIORITY_CONFIG`
- `STATUS_CONFIG`
- `ACTION_COLORS`
- `CONFIDENCE_COLORS`

Special component:

- `CaseAnalysisPanel`

### [frontend/src/types/index.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/types/index.ts)

Purpose:

- Shared frontend domain contracts

Why it matters:

- This file is the frontend-side schema index
- If backend response shapes change, this file is one of the first places that may need updates

