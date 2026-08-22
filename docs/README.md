# FraudSense Documentation

This folder is the source-of-truth documentation set for the current codebase in `FraudSense_ZM`.

It is written from the code as it exists now, not from older product descriptions.

## Audience

This documentation is for:

- New engineers onboarding to the repository
- Product teammates trying to understand what is implemented versus planned
- Operators deploying or debugging the stack
- Reviewers who need a dependency map before changing code

## What This Repo Is

FraudSense is a full-stack fraud intelligence platform composed of:

- A FastAPI backend for authentication, transaction scoring, alerts, cases, community intelligence, screenshot ingestion, and model management
- A React/Vite frontend for the internal operations interface and the public community-facing product page
- PostgreSQL for persistent application data
- Redis for velocity scoring
- Local ML model files stored on disk
- Docker Compose for local orchestration

## Documentation Map

- [architecture.md](/Users/banja/Desktop/FraudSense_ZM/docs/architecture.md)
- [backend.md](/Users/banja/Desktop/FraudSense_ZM/docs/backend.md)
- [frontend.md](/Users/banja/Desktop/FraudSense_ZM/docs/frontend.md)
- [data-and-api.md](/Users/banja/Desktop/FraudSense_ZM/docs/data-and-api.md)
- [flora.md](/Users/banja/Desktop/FraudSense_ZM/docs/flora.md)
- [flora-agent-platform.md](/Users/banja/Desktop/FraudSense_ZM/docs/flora-agent-platform.md)
- [module-inventory.md](/Users/banja/Desktop/FraudSense_ZM/docs/module-inventory.md)
- [code-atlas.md](/Users/banja/Desktop/FraudSense_ZM/docs/code-atlas.md)
- [dependency-map.md](/Users/banja/Desktop/FraudSense_ZM/docs/dependency-map.md)
- [research-lab-workflow.md](/Users/banja/Desktop/FraudSense_ZM/docs/research-lab-workflow.md)

## Current High-Level Product Areas

The codebase currently implements these product slices:

- Authenticated internal fraud operations dashboard
- Real-time transaction scoring with ensemble ML and rule signals
- Alert management
- Case management and case analysis
- Entity intelligence and relationship exploration
- Public community scam-number lookup and reporting
- Internal community moderation and business API key management
- Screenshot upload, OCR extraction, annotation queue, and retraining trigger flow

## Important Reality Checks

Some older README language in the repo still refers to:

- Kafka-based startup
- Synthetic-data-first training
- A slightly older route and feature set

The code has moved beyond that in some places and removed/changed behavior in others. When there is a conflict:

- Trust the source files
- Then trust the docs in this folder
- Treat the older root `README.md` as partially historical

## How To Read These Docs

If you are brand new:

1. Start with [architecture.md](/Users/banja/Desktop/FraudSense_ZM/docs/architecture.md)
2. Then read [backend.md](/Users/banja/Desktop/FraudSense_ZM/docs/backend.md) and [frontend.md](/Users/banja/Desktop/FraudSense_ZM/docs/frontend.md)
3. Use [data-and-api.md](/Users/banja/Desktop/FraudSense_ZM/docs/data-and-api.md) when you need table or endpoint details
4. Use [module-inventory.md](/Users/banja/Desktop/FraudSense_ZM/docs/module-inventory.md) when you need to find code quickly

## Scope Notes

This documentation covers:

- All first-party source files in `backend/app`, `backend/scripts`, `backend/tests`, `backend/migrations`, and `frontend/src`
- Runtime and deployment configuration in the repo root and top-level app folders

This documentation does not try to document:

- Files inside `backend/venv`
- Python bytecode in `__pycache__`
- External library internals
