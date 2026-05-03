# Frontend

## Overview

The frontend is a React application built with Vite and TypeScript.

Key top-level files:

- [main.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/main.tsx)
- [App.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/App.tsx)
- [index.css](/Users/banja/Desktop/FraudSense_ZM/frontend/src/index.css)

## Route Model

Routes are defined in [App.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/App.tsx).

Public route:

- `/community`

Protected shell:

- `/`
- `/transactions`
- `/alerts`
- `/cases`
- `/entities`
- `/community-ops`
- `/research`
- `/models`
- `/users`

Behavior:

- If the user is unauthenticated, `RequireAuth` redirects to `/community`
- Models and users routes render only for admins

## Auth State

Implemented in [AuthContext.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/context/AuthContext.tsx).

Responsibilities:

- Persist token and user in `localStorage`
- Hydrate session on app start
- Provide `login` and `logout`

Stored keys:

- `fs_token`
- `fs_user`

## API Access Layer

Centralized in [api.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/services/api.ts).

Global behaviors:

- Base URL comes from `VITE_API_URL`
- JSON content type is default
- Bearer token is attached automatically when present
- On `401`, the client clears session state and redirects to `/community`

Exported API groups:

- `authApi`
- `transactionsApi`
- `alertsApi`
- `casesApi`
- `dashboardApi`
- `modelsApi`
- `entitiesApi`
- `usersApi`
- `communityApi`
- `screenshotsApi`

## WebSocket Layer

Implemented in [websocket.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/services/websocket.ts).

Purpose:

- Subscribe to live backend transaction events
- Feed the dashboard’s live stream and refresh behavior

## Shared Components

### Common components

- [RiskBadge.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Common/RiskBadge.tsx)
- [ScoreBar.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Common/ScoreBar.tsx)
- [Spinner.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Common/Spinner.tsx)
- [StatCard.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Common/StatCard.tsx)

### Layout components

- [Layout.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Layout/Layout.tsx)
- [Sidebar.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Layout/Sidebar.tsx)
- [Header.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Layout/Header.tsx)
- [TopNav.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Layout/TopNav.tsx)
- [PublicNav.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Layout/PublicNav.tsx)

### Public components

- [HeroSection.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/components/Public/HeroSection.tsx)

## Page Responsibilities

- [Login.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Login.tsx): collect credentials and authenticate
- [Dashboard.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Dashboard.tsx): KPIs, charts, and live feed
- [Transactions.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Transactions.tsx): scoring form and transaction list
- [Alerts.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Alerts.tsx): alert queue and resolution
- [Cases.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Cases.tsx): case workflow, notes, analysis
- [Entities.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Entities.tsx): entity intelligence
- [Models.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Models.tsx): model metrics and retraining
- [Users.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Users.tsx): user administration
- [Research.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Research.tsx): research/article presentation
- [Community.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/Community.tsx): public marketing page, scam lookup, report submission, API pricing
- [CommunityOps.tsx](/Users/banja/Desktop/FraudSense_ZM/frontend/src/pages/CommunityOps.tsx): moderation queue and business key management

## Type System

Defined centrally in [types/index.ts](/Users/banja/Desktop/FraudSense_ZM/frontend/src/types/index.ts).

Contains:

- Risk and status union types
- Core interfaces for user, transaction, alert, case, dashboard, community, and API key data

