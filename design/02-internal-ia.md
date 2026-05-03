# FraudSense ZM - Internal Information Architecture

## Route Map

```
/login                          → Analyst authentication

/                               → Dashboard (Overview)
/transactions                   → Detection - Transaction scoring
/alerts                         → Detection - Alert queue
/cases                          → Investigations - Case management
/entities                       → Investigations - Entity intelligence
/community-ops                  → Intelligence - Community moderation
/models                         → Admin - ML model health
/users                          → Admin - User management
```

## Navigation Hierarchy

The private app uses a **grouped sidebar** model. Each group is a logical domain, not a flat list.

### Sidebar Structure

```
┌─────────────────────────────┐
│  FRAUDSENSE ZM              │
│  [Search / Hunt bar]        │
├─────────────────────────────┤
│                             │
│  OVERVIEW                   │
│  ● Dashboard                │
│                             │
│  DETECTION                  │
│  ○ Transactions             │
│  ○ Alerts            [●]    │
│                             │
│  INVESTIGATIONS             │
│  ○ Cases                    │
│  ○ Entities                 │
│                             │
│  INTELLIGENCE               │
│  ○ Community Ops            │
│  ○ Research                 │
│                             │
│  ─────────────────          │
│  ADMIN (role-gated)         │
│  ○ Users                    │
│  ○ ML Models                │
│                             │
├─────────────────────────────┤
│  All Systems Nominal v0.x   │
└─────────────────────────────┘
```

### Group Definitions

| Group | Pages | Purpose | Access |
|-------|-------|---------|--------|
| **Overview** | Dashboard | System-wide status, KPIs, live feed | All authenticated |
| **Detection** | Transactions, Alerts | Real-time scoring, alert triage | All authenticated |
| **Investigations** | Cases, Entities | Deep-dive analysis, network mapping | All authenticated |
| **Intelligence** | Community Ops, Research | Public DB moderation, threat intel | Community Ops: all; Research: all |
| **Admin** | Users, ML Models | System configuration, model health | `admin`, `super_admin` only |

### Current State vs. Target

| Current Route | Current Group | Target Group | Notes |
|---------------|---------------|--------------|-------|
| `/` | (none) | Overview | Correct |
| `/transactions` | Detection | Detection | Correct |
| `/alerts` | Detection | Detection | Correct |
| `/cases` | Investigation | Investigations | Rename group to plural |
| `/entities` | Investigation | Investigations | Correct |
| `/community-ops` | Intelligence | Intelligence | Correct |
| `/research` | Intelligence | Intelligence | Stub - needs data |
| `/models` | Admin | Admin | Correct |
| `/users` | Admin | Admin | Correct |
| `/screenshots` | Detection | - | **DEAD LINK** - remove or implement |

## Page-Level Information Architecture

### Dashboard (`/`)

**Purpose:** Live command center - at-a-glance system health and activity.

**Information Blocks (top to bottom):**

```
┌─────────────────────────────────────────────────────────────┐
│ KPI Rail (6 metrics, single row)                            │
│ [Total Txns] [Fraud Rate] [Open Alerts] [Active Cases]      │
│ [Community Reports] [Avg Score Time]                        │
├─────────────────────────────────────────────────────────────┤
│ Row 1: Charts (2-col)                                       │
│ [Fraud Trend Line Chart]  │  [Risk Distribution Donut]      │
├─────────────────────────────────────────────────────────────┤
│ Row 2: Live + Heat (2-col)                                  │
│ [Live Event Stream]         │  [Merchant Risk Heatmap]      │
├─────────────────────────────────────────────────────────────┤
│ Row 3: Snippets (3-col)                                     │
│ [Open Alert Pressure] │ [Community DB Activity] │ [OCR Queue]│
└─────────────────────────────────────────────────────────────┘
```

**Key interactions:**
- KPIs: clickable → drill into relevant page
- Live stream: auto-scrolling, pause on hover
- Alert pressure: color-coded urgency indicator
- OCR Queue: count of screenshots awaiting annotation

### Transactions (`/transactions`)

**Purpose:** Scoring workstation - input, score, analyze, act.

**Information Blocks:**

```
┌─────────────────────────────────────────────────────────────┐
│ Score Input Panel (top section)                             │
│ ┌──────────────────────┐  ┌───────────────────────────────┐ │
│ │ Form:                │  │ Scoring Output:               │ │
│ │  phone, amount,      │  │  [Risk Badge]                 │ │
│ │  merchant, channel   │  │  Score: XX/100                │ │
│ │  [Submit for Score]  │  │  Reason Stack:                │ │
│ │                      │  │    - reason 1 (weight)        │ │
│ │                      │  │    - reason 2 (weight)        │ │
│ │                      │  │    - reason 3 (weight)        │ │
│ │                      │  │  Recommended Action           │ │
│ │                      │  │  Community Hits: N            │ │
│ │                      │  │  Linked Entities: N           │ │
│ └──────────────────────┘  └───────────────────────────────┘ │
├─────────────────────────────────────────────────────────────┤
│ Historical Scored Transactions Table                        │
│ [filters] [search] [sort]                                   │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ Date │ Phone │ Amount │ Score │ Risk │ Action │ Details │ │
│ └─────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

**Key interactions:**
- Score form: instant results on submit
- Reason stack: expandable for detail
- Community hits: clickable → community report
- Table: expandable rows, column sort, filters

### Alerts (`/alerts`)

**Purpose:** Fast triage queue - prioritize, resolve, escalate.

**Information Blocks:**

```
┌─────────────────────────────────────────────────────────────┐
│ Filter Rail (left, collapsible)                             │
│ ┌───────────────────┐                                       │
│ │ Priority          │                                       │
│ │ Status            │                                       │
│ │ Fraud Type        │                                       │
│ │ Date Range        │                                       │
│ │ [Apply] [Reset]   │                                       │
│ └───────────────────┘                                       │
├──────────────────────────────┬──────────────────────────────┤
│ Alert Queue (center)         │ Detail Panel (right)         │
│ ┌──────────────────────────┐ │ ┌──────────────────────────┐ │
│ │ [P0] Alert title         │ │ │ Selected alert detail    │ │
│ │ score · time · type      │ │ │ Fraud reasons            │ │
│ ├──────────────────────────┤ │ │ Related transactions     │ │
│ │ [P1] Alert title         │ │ │ Linked entities          │ │
│ │ score · time · type      │ │ │ Confidence / severity    │ │
│ └──────────────────────────┘ │ │                          │ │
│                              │ │ [Resolve] [Escalate]     │ │
│                              │ │ [Create Case] [Dismiss]  │ │
│                              │ └──────────────────────────┘ │
└──────────────────────────────┴──────────────────────────────┘
```

**Key interactions:**
- Queue: priority-sorted, color-coded severity
- Detail: split-panel, no page navigation
- Actions: resolve shortcuts with reason dropdown
- Create case: auto-links alert to new case

### Cases (`/cases`)

**Purpose:** Investigation workspace - full case lifecycle management.

**Information Blocks:**

```
┌─────────────────────────────────────────────────────────────┐
│ Case Queue (left sidebar, 320px)                            │
│ ┌───────────────────┐                                       │
│ │ [New Case] button │                                       │
│ │ Search / Filter   │                                       │
│ ├───────────────────┤                                       │
│ │ Case # · Title    │                                       │
│ │ Status · Priority │                                       │
│ │ Assignee · Date   │                                       │
│ │ ...               │                                       │
│ └───────────────────┘                                       │
├──────────────────────────────┬──────────────────────────────┤
│ Case Workspace (main area)   │                              │
│ ┌──────────────────────────┐ │                              │
│ │ Tabs:                    │ │                              │
│ │ Summary │ Notes │        │ │                              │
│ │ Analysis │ Alerts │      │ │                              │
│ │ Entities │ Timeline      │ │                              │
│ ├──────────────────────────┤ │                              │
│ │ Active tab content       │ │                              │
│ │                          │ │                              │
│ │                          │ │                              │
│ └──────────────────────────┘ │                              │
└──────────────────────────────┴──────────────────────────────┘
```

**Tab Contents:**

| Tab | Content |
|-----|---------|
| **Summary** | Case title, status, priority, assignee, description, created/updated dates, linked alert count |
| **Notes** | Analyst notes thread, timestamped entries, add note input |
| **Analysis** | AI analysis output (current implementation), confidence scores, pattern detection results |
| **Linked Alerts** | Table of alerts attached to this case, quick-link to alert detail |
| **Connected Entities** | Entity list with risk scores, relationship types, activity volume |
| **Timeline** | Chronological event log - alerts, actions, notes, status changes |

**Key interactions:**
- Case queue: searchable, filterable, sortable
- Tab navigation: no page reload, instant switch
- AI analysis: collapsible, re-run capability
- Entity links: clickable → entity detail
- Timeline: auto-generated from case activity

### Entities (`/entities`)

**Purpose:** Network intelligence - understand relationships, spot clusters.

**Information Blocks:**

```
┌─────────────────────────────────────────────────────────────┐
│ Search & Filter Bar                                         │
│ [Search phone/IP/device/email] [Type filter] [Risk filter]  │
├─────────────────────────────────────────────────────────────┤
│ Entity Table                                                │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ Entity │ Type │ Risk │ Activity │ Last Seen │ Links │ ⚡ │ │
│ ├────────┼──────┼──────┼──────────┼───────────┼───────┼────│ │
│ │ +57... │Phone │ HIGH │ 47 txns  │ 2h ago    │ 12    │ →  │ │
│ │ 192... │ IP   │ MED  │ 23 txns  │ 1d ago    │ 8     │ →  │ │
│ └─────────────────────────────────────────────────────────┘ │
├─────────────────────────────────────────────────────────────┤
│ Entity Detail Panel (expandable row or side panel)          │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ Entity Card                                             │ │
│ │ [Risk Badge] [Type Icon]                                │ │
│ │ Primary identifier                                     │ │
│ │ Risk score · Activity volume · Last seen                │ │
│ │ Connected node count                                    │ │
│ ├─────────────────────────────────────────────────────────┤ │
│ │ Relationships                                           │ │
│ │ [Account] - linked to - [Device] (shared session)       │ │
│ │ [Phone] - used by - [Account] (3 accounts)              │ │
│ │ [IP] - accessed from - [Device] (12 times)              │ │
│ ├─────────────────────────────────────────────────────────┤ │
│ │ Suspicious Clusters                                      │ │
│ │ Cluster A: 5 accounts, 2 devices, 1 IP - HIGH risk     │ │
│ │ Cluster B: 3 accounts, 1 phone - MEDIUM risk           │ │
│ └─────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

**Key interactions:**
- Search: multi-type (phone, IP, device, email)
- Risk filter: critical/high/medium/low
- Expandable row: full entity detail inline
- Relationships: categorized by type (shared device, same IP, linked account)
- Clusters: auto-detected suspicious groupings

### Community Ops (`/community-ops`)

**Purpose:** Moderation console - review, verify, manage public intelligence.

**Information Blocks:**

```
┌─────────────────────────────────────────────────────────────┐
│ Moderation Queue (left, 380px)                              │
│ ┌───────────────────┐                                       │
│ │ Status: Pending   │                                       │
│ │ Type: All         │                                       │
│ │ Priority: All     │                                       │
│ ├───────────────────┤                                       │
│ │ Report # · Type   │                                       │
│ │ Phone · Time      │                                       │
│ │ Verifications · ⚡ │                                       │
│ └───────────────────┘                                       │
├──────────────────────────────┬──────────────────────────────┤
│ Review Panel (main)          │                              │
│ ┌──────────────────────────┐ │                              │
│ │ Report Detail            │ │                              │
│ │ Phone number, category   │ │                              │
│ │ Reporter info, timestamp │ │                              │
│ │ Description              │ │                              │
│ ├──────────────────────────┤ │                              │
│ │ Evidence Preview         │ │                              │
│ │ [Screenshots if attached]│ │                              │
│ │ [Transaction context]    │ │                              │
│ ├──────────────────────────┤ │                              │
│ │ Notes + Decision         │ │                              │
│ │ [Verify] [Reject]        │ │                              │
│ │ [Category selector]      │ │                              │
│ │ [Internal notes field]   │ │                              │
│ └──────────────────────────┘ │                              │
├──────────────────────────────┴──────────────────────────────┤
│ API Key Activity Table (bottom section)                     │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ Business │ Key ID │ Hits/Day │ Status │ Last Active │ ⚡ │ │
│ └─────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

**Key interactions:**
- Queue: prioritized by verification count, recency
- Evidence: preview screenshots inline
- Decision: one-click verify/reject with category
- API keys: usage monitoring, enable/disable toggle

### Models (`/models`) - Admin Only

**Purpose:** Model health and training readiness monitoring.

**Information Blocks:**

```
┌─────────────────────────────────────────────────────────────┐
│ Model Status Cards                                          │
│ ┌───────────────┐ ┌───────────────┐ ┌───────────────┐       │
│ │ Model A       │ │ Model B       │ │ Model C       │       │
│ │ [LOADED]      │ │ [LOADING]     │ │ [STANDBY]     │       │
│ │ v2.3.1        │ │ v2.4.0-rc     │ │ v2.2.0        │       │
│ │ Acc: 94.2%    │ │ Acc: --       │ │ Acc: 91.8%    │       │
│ └───────────────┘ └───────────────┘ └───────────────┘       │
├─────────────────────────────────────────────────────────────┤
│ Feature Importance (bar chart)                              │
│ [Feature name] ████████████████ 0.82                        │
│ [Feature name] ████████████ 0.64                            │
│ [Feature name] ████████ 0.41                                │
├─────────────────────────────────────────────────────────────┤
│ Training Readiness                                          │
│ ┌───────────────────────┐ ┌───────────────────────────────┐ │
│ │ Source Summary        │ │ Retraining Threshold          │ │
│ │ Screenshots: 1,247    │ │ Next retrain: 500 new samples │ │
│ │ Verified reports: 892 │ │ Current: 347/500              │ │
│ │ Confirmed fraud: 2,103│ │ [Progress bar]                │ │
│ └───────────────────────┘ └───────────────────────────────┘ │
├─────────────────────────────────────────────────────────────┤
│ Last Loaded: 2026-04-30 14:22 UTC                           │
│ [Trigger Retrain] [Rollback] [Export Report]                │
└─────────────────────────────────────────────────────────────┘
```

### Users (`/users`) - Admin Only

**Purpose:** Analyst and admin account management.

**Information Blocks:**
- User table: name, email, role, status, last active
- Create user modal: name, email, role selector
- Role management: analyst, admin, super_admin
- Status: active, suspended, pending

## Permission Matrix

| Page | analyst | admin | super_admin |
|------|---------|-------|-------------|
| Dashboard | View | View | View |
| Transactions | View + Score | View + Score | View + Score |
| Alerts | View + Resolve | View + Resolve | View + Resolve |
| Cases | View + Create + Edit | View + Create + Edit | View + Create + Edit |
| Entities | View | View | View |
| Community Ops | Moderate | Moderate + API keys | Full |
| Research | View | Edit | Edit |
| Models | - | View | View + Retrain |
| Users | - | View + Edit | Full |

## Dead Ends to Resolve

1. `/screenshots` - referenced in Sidebar but no route exists. Either:
   - Remove from Sidebar (recommended for now)
   - Implement as a page (future: screenshot upload/annotation interface)

2. `/research` - route exists but data array is empty. Either:
   - Populate with actual content
   - Hide from nav until ready
