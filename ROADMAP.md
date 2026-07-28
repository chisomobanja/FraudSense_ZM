# FraudSense Roadmap

This roadmap is the working continuation point for the repo.

## North Star

Turn FraudSense into a multi-surface fraud prevention platform with:

- a normal API-driven detection path
- a Flora control plane for policy, agents, and deployment routing
- an extension-assisted workflow
- future partner, embedded, and edge deployment methods

## What Exists Now

- Transaction scoring
- Alerts and cases
- Entity intelligence
- Community scam lookup and reporting
- Screenshot OCR and retraining
- ML model management and versioning
- Flora control-plane foundation

## Current Build Order

### 1. Flora core control plane

- keep Flora as the central manager layer
- register deployments, policies, agents, signals, actions, and audits
- expose Flora status and admin operations
- connect Flora to live transaction events

### 2. Flora agent layer

- add concrete watcher agents
- transaction watcher
- velocity watcher
- entity graph watcher
- community reputation watcher
- drift watcher

### 3. Flora decision routing

- allow Flora to recommend or execute actions
- wire Flora decisions back into alerts, cases, and transaction status
- add guardrails for approved actions

### 4. Deployment methods

- normal backend/API flow
- browser extension flow
- embedded/SDK flow
- partner API flow
- edge agent flow

### 5. Operator experience

- Flora health dashboard
- agent registration and heartbeat view
- policy editor
- action audit timeline

### 6. Prevention automation

- hold/block/review flows
- escalation workflows
- notifications and downstream integrations

### 7. Production hardening

- tests for Flora workflows
- stronger migration coverage
- load/performance checks
- build validation for frontend and backend

## Suggested Continuation Point

If you are resuming work later, start here:

1. `backend/app/flora/`
2. `backend/app/api/v1/flora.py`
3. `backend/app/models/flora.py`
4. `frontend/src/pages/Flora.tsx`

## Next Small Wins

- add actual watcher-agent modules
- add Flora policy update endpoints
- route high-risk Flora actions into alert/case updates
