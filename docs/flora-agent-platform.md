# Flora Agent Platform

Flora is the manager layer for FraudSense.

This document defines the intended product shape for Flora as an account-based agent platform:

- a customer creates an account
- the account owns a Flora manager workspace
- the account can enroll one or more agent nodes
- each agent node installs on a machine or environment under that account
- the manager can see all agents, policies, signals, and actions in one place

This is the blueprint for turning Flora from a backend control plane into a customer-facing agent platform.

## Product Vision

Flora should work like a managed fleet platform.

The customer experience should be:

1. Create an account.
2. Enter the Flora manager workspace.
3. Generate an installer or enrollment token.
4. Install agents on one or more nodes.
5. See live health, signals, and actions in the Flora dashboard.
6. Push policies, monitor behavior, and respond to fraud in real time.

## Core Concepts

### Account

An account represents one customer organization or tenant.

It owns:

- policies
- agent registrations
- deployment settings
- action history
- signals and audit records

### Manager Workspace

The Flora manager workspace is the central UI and API surface for the account.

It should let the user:

- create and version policies
- generate enrollment material
- register and revoke agents
- monitor live nodes
- inspect actions and audit logs
- view risk signals from all connected deployments

### Agent Node

An agent node is one installed Flora instance on a machine or environment.

Examples:

- server node
- edge node
- desktop node
- browser-integrated node
- partner API node

Each node should have:

- a unique identity
- a tenant/account binding
- a version
- a capability set
- a health status
- a heartbeat history
- an audit trail

### Enrollment Package

The installer or enrollment package is the onboarding artifact that ties a new node to an account.

It should contain or derive:

- account ID or tenant ID
- manager URL
- one-time enrollment token
- signed config profile
- allowed capabilities
- initial policy bundle

The package should not be a raw, generic download with no identity.

## Expected Lifecycle

### 1. Account creation

The customer signs up and creates a Flora-enabled account.

At this point, the account has:

- a manager workspace
- default policy bundle
- zero or more deployments

### 2. Enrollment generation

The manager generates an enrollment artifact for a new node.

That artifact can be:

- an installer
- a bootstrap script
- a signed config file
- an enrollment token

### 3. Agent installation

The node installs the agent and connects to Flora.

The agent should:

- authenticate itself
- claim its tenant/account
- register capabilities
- receive an initial policy bundle
- start heartbeats

### 4. Live operation

Once enrolled, the node reports:

- heartbeats
- signals
- local watcher results
- policy execution results
- action acknowledgements

### 5. Manager oversight

The Flora workspace shows:

- connected agents
- last heartbeat
- health score
- risk signals
- policy versions
- actions taken
- audit history

### 6. Policy updates

The customer can push new policies or policy versions.

Agents should receive:

- updated thresholds
- updated actions
- updated watch rules
- updated capabilities

### 7. Revocation

If a node is compromised or decommissioned, the manager should be able to revoke it.

That should disable:

- future enrollment
- policy pulls
- trusted action execution

## Recommended Data Model

For the account-based Flora platform, the long-term backend should persist these objects:

- `flora_account`
- `flora_enrollment_token`
- `flora_agent`
- `flora_agent_heartbeat`
- `flora_agent_event`
- `flora_policy`
- `flora_policy_version`
- `flora_deployment`
- `flora_action`
- `flora_action_audit`

Suggested meaning:

- `flora_account`: the customer organization
- `flora_enrollment_token`: one-time enrollment artifact for new nodes
- `flora_agent`: a registered node
- `flora_agent_heartbeat`: liveness and health checks
- `flora_agent_event`: signals or watcher output from the node
- `flora_policy`: a policy definition owned by the account
- `flora_policy_version`: versioned snapshots of the policy
- `flora_deployment`: a logical deployment surface or node group
- `flora_action`: a decision or control action
- `flora_action_audit`: immutable audit history

## Installation Modes

Flora should support multiple deployment modes over time.

### Managed installer

An installer package the customer runs on a node.

Best for:

- servers
- desktops
- edge devices

### Enrollment token

A lightweight bootstrap token used by the node to register itself.

Best for:

- API-integrated environments
- scripted deployments
- ephemeral nodes

### Extension package

A browser or client-side extension that feeds Flora with user-context events.

Best for:

- analyst workflows
- call center workflows
- scam verification workflows

### Embedded SDK

An integration package embedded into another product.

Best for:

- partner platforms
- white-label distribution

## Manager Responsibilities

The Flora manager should own:

- account isolation
- policy control
- enrollment issuance
- agent lifecycle
- live health
- signal aggregation
- action routing
- audit logs
- revocation

## Agent Responsibilities

Agents should be lightweight and focused.

They should:

- collect local signals
- apply assigned policy
- report watcher results
- submit heartbeats
- request updates
- execute approved actions under policy

## Security Expectations

The enrollment flow should include:

- one-time tokens
- expiration windows
- signed configuration
- tenant binding
- capability restrictions
- revocation support

Agents should never be treated as anonymous callers.

Every agent should be tied to:

- an account
- a deployment
- a version
- an identity

## What Flora Should Show in the UI

The manager workspace should surface:

- agent fleet list
- agent health
- version status
- policy bundles
- recent signals
- recent actions
- audit history
- enrollment controls

## Recommended First Installable Form

The most practical first installable Flora form is:

1. account creation
2. enrollment token generation
3. lightweight agent installer
4. manager dashboard with fleet visibility

That gives you a real customer workflow without needing to solve every deployment method at once.

## Build Order

If we implement this in the repo, the recommended sequence is:

1. add Flora account and enrollment tables
2. add enrollment token issuance and revocation
3. add an install/bootstrap endpoint for agents
4. add agent pull/heartbeat APIs
5. add manager UI for fleet control
6. add agent packaging for the first deployment mode

## Continuation Point

If you are continuing work later, start with:

- `backend/app/models/flora.py`
- `backend/app/api/v1/flora.py`
- `backend/app/flora/runtime.py`
- `frontend/src/pages/Flora.tsx`

The next backend step should be account and enrollment support.
