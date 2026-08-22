# Research Lab Workflow

This repo is no longer just a fraud-scoring demo. It now supports a simple fraud-research-lab workflow:

1. Define techniques in the FraudSense matrix
2. Train or import model bundles
3. Compare bundles on the same dataset
4. Shadow-test on real transaction samples
5. Feed findings back into synthetic scenario design and detector tuning

## Goals

- Build a mobile-money-fraud knowledge base around `FZ-TXXX` techniques
- Evaluate multiple model bundles instead of treating one model as absolute truth
- Use synthetic training as the baseline while preparing for real-world validation
- Keep the system useful for analysts even before provider-grade integrations arrive

## Model Bundle Strategy

Current repo pattern:

- `trained_models/`
  The active bundle used by the backend on startup

- `trained_models_backup_*`
  Older bundles preserved for rollback or comparison

- exported bundle folders such as `fraudsense_zambia_synthetic_v1_models_*`
  Research outputs from notebooks or offline training runs

Recommended practice:

- Keep one active bundle in `trained_models/`
- Preserve every serious candidate bundle in a timestamped folder
- Compare bundles against the same evaluation dataset before switching the active bundle

## Real-Data Shadow Testing

Use:

```bash
python backend/scripts/evaluate_model_bundle.py \
  --csv /path/to/real_transactions.csv \
  --models-dir trained_models \
  --models-dir trained_models_backup_20260821_151009 \
  --output-json /tmp/fraudsense_eval.json
```

What the script does:

- loads one or more model bundles
- parses a CSV or TSV into FraudSense transaction fields
- scores the same dataset with each bundle
- produces risk-rate summaries even without labels
- computes precision/recall/F1 when `is_fraud` labels are present
- surfaces top alerts and common reasons for analyst review

## Supported Dataset Shapes

The evaluator auto-maps common fields such as:

- `amount`
- `sender_account`
- `receiver_account`
- `provider`
- `payment_method`
- `merchant_category`
- `location_country`
- `location_city`
- `is_vpn`
- `is_proxy`
- `timestamp`
- `is_fraud`

It also recognizes several aliases like `nameOrig`, `nameDest`, `label`, `class`, and `isFraud`.

## Reading the Output

The evaluator reports:

- bundle metadata
- dataset label coverage
- average score and risk-rate distribution
- shadow-mode high-risk metrics at the repo risk threshold
- classifier metrics at the model's tuned threshold
- top reasons and flagged provider/merchant breakdowns

Use it to answer questions like:

- Which bundle is more conservative on real traffic?
- Which bundle catches more known fraud rows?
- Which merchant categories create most high-risk alerts?
- Are we over-flagging one provider or one corridor?

## Limits

The evaluator is intentionally honest about current constraints:

- no live provider APIs
- no live carrier USSD telemetry
- no live community-intel lookup during offline runs
- no Redis-backed velocity state in offline CSV evaluation

That means the script is for research evaluation, not production certification.

## Recommended Next Loop

1. Run the evaluator on a small real-world dataset
2. Compare the Zambia synthetic bundle against the older public-data bundle
3. Inspect false positives and missed fraud rows
4. Update synthetic scenario generation and detector thresholds
5. Re-train and evaluate again

That loop is the core of the FraudSense research lab.
