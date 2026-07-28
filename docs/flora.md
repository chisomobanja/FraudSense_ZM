# Flora

Flora is the FraudSense control plane.

It is the manager layer that coordinates models, policies, agents, deployment methods, and response actions across the platform.

Flora does not replace the existing fraud engines. Instead, it sits above them and decides:

- what to monitor
- which detection methods should run
- how signals should be fused
- what response to take
- where that response should be delivered
- how every decision is logged and audited

Think of Flora as the orchestration layer for a multi-surface fraud product, similar to how endpoint security platforms separate their sensor layer from the central manager.

## Why Flora Exists

FraudSense already has strong detection components:

- transaction scoring
- community intelligence
- graph analysis
- velocity rules
- anomaly detection
- model management
- WebSocket live feed

What is missing is a single coordinating plane that can:

- own policy
- own deployment routing
- own real-time agent coordination
- own model bundle selection
- own the prevention workflow across different channels

That is Flora.

## Flora Responsibilities

Flora should own these responsibilities:

### 1. Policy and model orchestration

Flora decides which model bundle, thresholds, and rules apply to a tenant, deployment method, or agent group.

Examples:

- high-value merchant traffic gets a stricter velocity policy
- extension-originated signals use a lighter, fast-response policy
- community lookup requests use reputation and report-history policy

### 2. Agent coordination

Flora registers agents, checks their health, assigns work, and collects results.

An agent is a lightweight watcher or executor. It can:

- observe a signal
- enrich a signal
- score a signal
- recommend an action
- execute a safe action under policy

### 3. Deployment routing

Flora routes the same fraud intelligence through multiple deployment methods.

The same backend intelligence may be consumed by:

- the normal web/API product
- the browser extension
- partner integrations
- future SDKs
- on-prem or edge agents

### 4. Action control

Flora determines what happens next after detection:

- allow
- review
- hold
- block
- enrich
- alert
- escalate

### 5. Audit and observability

Flora should keep a complete trail of:

- agent heartbeats
- policy versions
- model versions
- input signals
- emitted recommendations
- approved actions
- executed actions

## Deployment Methods

FraudSense should treat deployment as a set of surfaces, not a single app mode.

### Normal method

This is the current core backend/API path.

Characteristics:

- transaction scoring happens in the backend
- alerts and cases are created centrally
- analysts review outcomes in the dashboard
- best for internal use and direct API integration

### Extension method

This is the browser/desktop assist layer.

Characteristics:

- catches phone numbers, scam links, or contextual signals in the browser
- lets users look up risk quickly
- can report suspicious content back to Flora
- best for analysts, operations, call centers, and field users

### API method

This is the partner-facing method.

Characteristics:

- external systems send events to FraudSense
- FraudSense returns scores, decisions, and enrichment
- Flora can control tiering, usage, and policy differences

### Embedded method

This is a future SDK/widget style method.

Characteristics:

- fraud checks live inside another product
- partner app keeps its own UX while Flora provides the control plane

### Agent method

This is the edge or watcher method.

Characteristics:

- agents observe streams, logs, sessions, or device signals
- agents apply local policy and report upstream
- useful for real-time prevention closer to the event source

## Flora Architecture

Flora should be organized into these layers:

### Control plane

Owns system-wide orchestration.

Possible responsibilities:

- register tenants and deployments
- manage policies
- distribute model bundles
- approve actions
- manage agent groups

### Agent plane

Owns the workers that watch or act in real time.

Possible agent types:

- transaction agent
- velocity agent
- entity graph agent
- community reputation agent
- drift agent
- extension agent

### Event plane

Owns the flow of signals between agents and Flora.

Possible sources:

- scored transactions
- WebSocket live feed
- community reports
- extension events
- webhook payloads
- file or batch imports

### Decision plane

Owns the final response logic.

Possible outputs:

- score
- explanation
- risk level
- action recommendation
- alert
- case update
- notification

## Flora Data Model

If Flora becomes a first-class backend subsystem, it should eventually have explicit tables or equivalent persisted objects for:

- `flora_deployment`
- `flora_agent`
- `flora_agent_heartbeat`
- `flora_policy`
- `flora_policy_version`
- `flora_model_bundle`
- `flora_signal`
- `flora_action`
- `flora_action_audit`

Suggested meanings:

- `flora_deployment`: one deployment surface, such as normal, extension, API, or embedded
- `flora_agent`: a registered watcher/executor
- `flora_agent_heartbeat`: liveness and health history
- `flora_policy`: a named policy set
- `flora_policy_version`: versioned policy snapshots
- `flora_model_bundle`: the model/rule package assigned to a target
- `flora_signal`: a real-time event or enrichment result
- `flora_action`: a recommended or executed response
- `flora_action_audit`: immutable history of decisions

## Flora Runtime Behavior

At runtime, Flora should follow this general loop:

1. Ingest an event from a deployment method or agent.
2. Resolve tenant, deployment, policy, and model bundle.
3. Run the required detectors or enrichers.
4. Produce a normalized signal.
5. Decide whether to allow, review, hold, block, or escalate.
6. Broadcast the outcome to the dashboard or downstream systems.
7. Write an audit record.

## Flora And Existing FraudSense Components

Flora should reuse, not replace, the current backend:

- `fraud_scoring.py` remains the scoring core
- `model_manager.py` remains the model loading and refresh core
- `velocity_engine.py` remains the fast counter layer
- `graph_analyzer.py` remains the graph signal layer
- `community_intelligence.py` remains the reputation layer
- `websocket.py` remains the live delivery mechanism

Flora sits above those components and coordinates them.

## Initial Implementation Target

The first Flora implementation should be small and practical:

- a `flora` backend package or service layer
- a policy registry
- a deployment registry
- an agent heartbeat model
- an action log model
- one manager API to inspect health and routing
- one agent loop that consumes the existing live transaction stream

This keeps the system understandable while making Flora real.

## Recommended First Agents

Start with agents that map naturally to existing code:

- transaction watcher
- velocity watcher
- entity correlation watcher
- community reputation watcher
- drift watcher

Those give Flora immediate value without requiring a full rewrite.

## Recommended First Deployment Matrix

| Deployment Method | Primary Use | Flora Role |
|-------------------|-------------|------------|
| Normal | Core API/dashboard scoring | Route policy and model bundles |
| Extension | Browser assist and public lookup | Return light, fast decisions |
| API | Partner integrations | Tiering, auth, usage, response routing |
| Embedded | SDK/widget | Policy selection and audit |
| Agent | Edge or watcher automation | Health, coordination, action approval |

## Open Design Questions

These should be decided before implementation expands too far:

- Should Flora be a separate service or an internal backend module first?
- Which actions can agents execute without manual approval?
- Which signals are allowed to leave the local environment?
- Which deployment methods need tenant-specific policy?
- How much autonomy should edge agents have?

## Best Starting Point

If we want Flora to land cleanly in the existing repo, the best first step is:

1. add a `backend/app/flora/` package
2. define the agent, policy, deployment, and action schemas
3. expose an admin API for Flora status
4. connect Flora to the live transaction stream
5. add a simple dashboard page to inspect Flora health

That gives the platform a real control plane without disturbing the current scoring path.
