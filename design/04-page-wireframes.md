# FraudSense ZM - Page Wireframes

## Wireframe 1: /community (Public Enterprise Site)

### Viewport: Desktop (1440px)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│ [NAV BAR - fixed, glass on scroll]                                              │
│ FRAUDSENSE ZM    Platform   Solutions   Community Lookup   API & Pricing   About │
│                                                       [Book a Demo] [Login]     │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [HERO SECTION - py-24, max-w-7xl]                                              │
│                                                                                 │
│  ┌──────────────────────────────┐    ┌──────────────────────────────────────┐   │
│  │                              │    │                                      │   │
│  │  AI Fraud Intelligence for   │    │  [Stylized Platform Preview]         │   │
│  │  Mobile Money, Fintech,      │    │                                      │   │
│  │  and Banks in Africa         │    │  ┌────────────────────────────┐      │   │
│  │                              │    │  │  Score: 87  [CRITICAL]     │      │   │
│  │  Detect fraud in real time,  │    │  │  ━━━━━━━━━━━━━━━━          │      │   │
│  │  investigate linked entities,│    │  │  Reasons:                  │      │   │
│  │  and turn public scam        │    │  │  • Community match (0.42)  │      │   │
│  │  intelligence into           │    │  │  • Device fingerprint (0.31│      │   │
│  │  operational decisions.      │    │  │  • Velocity anomaly (0.14) │      │   │
│  │                              │    │  │                            │      │   │
│  │  [Book a Demo] [Free Lookup] │    │  │  Linked Entities: 7  →     │      │   │
│  │                              │    │  └────────────────────────────┘      │   │
│  │  ── Real-time scoring        │    │  [Overlay: radar/grid texture]       │   │
│  │  ── Community-verified intel │    │  [Accent glow edges]                 │   │
│  │  ── Analyst workflow         │    │                                      │   │
│  │  ── Screenshot retraining    │    │                                      │   │
│  │                              │    │                                      │   │
│  └──────────────────────────────┘    └──────────────────────────────────────┘   │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [DATA STRIP DIVIDER]                                                           │
│  SCORING_ACTIVE │ ENTITIES: 14,203 │ REPORTS: 8,947 │ MODELS: 3 LOADED         │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [PLATFORM OVERVIEW - "One Platform. Five Fraud Signals."]                      │
│  py-20, max-w-7xl, text-center                                                  │
│                                                                                 │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌───────────┐ │
│  │    [icon]   │ │    [icon]   │ │    [icon]   │ │    [icon]   │ │   [icon]  │ │
│  │             │ │             │ │             │ │             │ │           │ │
│  │ Community   │ │ Real-Time   │ │ Alerts &    │ │ Entity      │ │ Screenshot│ │
│  │ Intelligence│ │ Scoring     │ │ Cases       │ │ Graphs      │ │ Intelligence│ │
│  │             │ │             │ │             │ │             │ │           │ │
│  │ Public scam │ │ Sub-second  │ │ Triage,     │ │ Map linked  │ │ OCR       │ │
│  │ reports,    │ │ risk        │ │ investigate,│ │ accounts,   │ │ evidence →│ │
│  │ verified    │ │ decisions   │ │ resolve     │ │ devices,    │ │ retrain   │ │
│  │ by analysts │ │ with reasons│ │             │ │ IPs         │ │           │ │
│  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘ └───────────┘ │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [FRAUD LIFECYCLE - "From Signal to Intelligence"]                              │
│  py-20, max-w-7xl                                                               │
│                                                                                 │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐                  │
│  │   [1]    │───▶│   [2]    │───▶│   [3]    │───▶│   [4]    │                  │
│  │ Community│    │Transaction│    │  Alert   │    │Investig. │                  │
│  │  Signal  │    │ Scoring   │    │Generation│    │  Case    │                  │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘                  │
│       │                                                    │                    │
│       ▼                                                    ▼                    │
│  ┌──────────┐                                        ┌──────────┐              │
│  │   [6]    │◀───────────────────────────────────────│   [5]    │              │
│  │Retraining│                                        │  Entity   │              │
│  │  Loop    │                                        │  Network  │              │
│  └──────────┘                                        └──────────┘              │
│                                                                                 │
│  Each step: icon + number + title + 1-line description                         │
│  Arrows: accent-colored, subtle                                                 │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [PRODUCT PILLARS - Detail Blocks]                                              │
│  py-20, max-w-7xl                                                               │
│                                                                                 │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  REAL-TIME FRAUD DETECTION                                              │    │
│  │                                                                         │    │
│  │  Sub-second risk decisions powered by explainable AI. Every score comes  │    │
│  │  with a reason stack so your team knows exactly why a transaction was    │    │
│  │  flagged.                                                                │    │
│  │                                                                         │    │
│  │  • Risk scores 0-100 with confidence levels                            │    │
│  │  • Explainable reason weights per factor                               │    │
│  │  • Real-time API for transaction screening                             │    │
│  │  • Mobile money and bank transfer support                              │    │
│  │                                      [Score UI mockup / diagram]        │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                 │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  COMMUNITY SCAM INTELLIGENCE                                            │    │
│  │  ... (same structure) ...                                                │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  INVESTIGATION & CASE MANAGEMENT                                        │    │
│  │  ... (same structure) ...                                                │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  ENTITY RELATIONSHIP ANALYSIS                                           │    │
│  │  ... (same structure) ...                                                │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │  SCREENSHOT OCR & CONTINUOUS LEARNING                                   │    │
│  │  ... (same structure) ...                                                │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [INDUSTRY USE CASES - "Built for Your Fraud Landscape"]                        │
│  py-20, max-w-7xl                                                               │
│                                                                                 │
│  [Tab pills: Banks | Mobile Money | Fintechs | Payment Processors | Marketplaces│
│                                                                                 │
│  ┌────────────────────────────────────┐  ┌──────────────────────────────────┐  │
│  │                                    │  │                                  │  │
│  │  The Problem:                      │  │  Where FraudSense Fits:          │  │
│  │  Account takeover and mule         │  │  Real-time scoring catches       │  │
│  │  networks targeting digital        │  │  suspicious behavior before      │  │
│  │  banking channels.                 │  │  funds leave the institution.    │  │
│  │                                    │  │  Entity graphs expose mule       │  │
│  │                                    │  │  networks across accounts.       │  │
│  │                                    │  │                                  │  │
│  │                                    │  │  Output:                         │  │
│  │                                    │  │  → Blocked fraudulent transfers  │  │
│  │                                    │  │  → Compliance-ready reports      │  │
│  │                                    │  │  → Network intelligence          │  │
│  └────────────────────────────────────┘  └──────────────────────────────────┘  │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [COMMUNITY INTELLIGENCE - "The community layer that powers the enterprise"]    │
│  py-20, max-w-7xl, bg-surface                                                   │
│                                                                                 │
│  ┌───────────────────────────────────────────────────────────────────────┐      │
│  │                                                                       │      │
│  │  "The community layer that powers the enterprise layer"               │      │
│  │                                                                       │      │
│  │  ┌──────────────────────────────┐    ┌────────────────────────────┐   │      │
│  │  │  Quick Number Lookup         │    │  How It Works              │   │      │
│  │  │                              │    │                            │   │      │
│  │  │  [+260 97 XXX XXXX] [Check] │    │  1. Public reports submitted │   │      │
│  │  │                              │    │  2. Analyst verification    │   │      │
│  │  │  [Result appears here]       │    │  3. Fraud categorization    │   │      │
│  │  │  Risk: SAFE / FRAUD          │    │  4. API for businesses      │   │      │
│  │  │  Community reports: N        │    │  5. Verified → score boost  │   │      │
│  │  └──────────────────────────────┘    └────────────────────────────┘   │      │
│  │                                                                       │      │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐                         │      │
│  │  │ 8,947  │ │ 6,234  │ │   12   │ │ 1.2M   │                         │      │
│  │  │Reports │ │Verified│ │Categories│ │API hits │                         │      │
│  │  └────────┘ └────────┘ └────────┘ └────────┘                         │      │
│  │                                                                       │      │
│  └───────────────────────────────────────────────────────────────────────┘      │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [SCREENSHOT INTELLIGENCE - "Train on real evidence"]                           │
│  py-20, max-w-7xl                                                               │
│                                                                                 │
│  ┌───────────────────────────────────────────────────────────────────────┐      │
│  │                                                                       │      │
│  │  "Train on real evidence, not just synthetic patterns"                │      │
│  │                                                                       │      │
│  │  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐        │      │
│  │  │          │    │          │    │          │    │          │        │      │
│  │  │ [Upload] │───▶│  [OCR]   │───▶│ [Confirm]│───▶│[Retrain] │        │      │
│  │  │          │    │          │    │          │    │          │        │      │
│  │  │  Screenshot│    │ Extract  │    │ Analyst  │    │ Model    │        │      │
│  │  │  of fraud │    │ text &   │    │ verifies │    │ learns   │        │      │
│  │  │           │    │ data     │    │ & labels │    │ patterns │        │      │
│  │  └──────────┘    └──────────┘    └──────────┘    └──────────┘        │      │
│  │                                                                       │      │
│  │  Why it matters:                                                      │      │
│  │  • Real fraud patterns from actual victims                           │      │
│  │  • Analyst-verified labels, not synthetic data                       │      │
│  │  • Continuous improvement from field evidence                        │      │
│  │  • Africa-specific fraud typologies                                  │      │
│  └───────────────────────────────────────────────────────────────────────┘      │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [TRUST & PROOF]                                                                │
│  py-16, max-w-7xl, text-center                                                  │
│                                                                                 │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐                   │
│  │ [icon]  │ │ [icon]  │ │ [icon]  │ │ [icon]  │ │ [icon]  │                   │
│  │ Built   │ │ Analyst │ │ Explain-│ │ Struct- │ │ Graph-  │                   │
│  │ for     │ │ reviewed│ │ able    │ │ ured    │ │ based   │                   │
│  │ Zambia  │ │ reports │ │ decisions│ │workflows│ │detection│                   │
│  │ & Africa│ │         │ │         │ │         │ │         │                   │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘                   │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [API & PRICING]                                                                │
│  py-20, max-w-7xl                                                               │
│                                                                                 │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐                            │
│  │    FREE      │ │   BUSINESS   │ │  ENTERPRISE  │                            │
│  │              │ │              │ │              │                            │
│  │ $0/month     │ │ Custom       │ │ Custom       │                            │
│  │              │ │              │ │              │                            │
│  │ • Lookup     │ │ • API access │ │ • Dedicated  │                            │
│  │ • Submit     │ │ • Real-time  │ │   instance   │                            │
│  │ • Basic stats│ │   scoring    │ │ • Custom     │                            │
│  │ • Community  │ │ • Webhooks   │ │   models     │                            │
│  │   access     │ │ • Dashboard  │ │ • SLA        │                            │
│  │              │ │ • Priority   │ │ • Onboarding │                            │
│  │              │ │   support    │ │              │                            │
│  │ [Start Free] │ │ [Contact]    │ │ [Book Demo]  │                            │
│  └──────────────┘ └──────────────┘ └──────────────┘                            │
│                                                                                 │
│  ┌─────────────────────────────────────────────────────────────────────┐        │
│  │  API Example                                                        │        │
│  │                                                                     │        │
│  │  POST /api/v1/score                                                 │        │
│  │  { "phone": "+26097XXXXXXX", "amount": 5000, "channel": "momo" }   │        │
│  │                                                                     │        │
│  │  Response:                                                          │        │
│  │  { "score": 87, "risk": "critical", "reasons": [...], "action":     │        │
│  │    "block" }                                                        │        │
│  └─────────────────────────────────────────────────────────────────────┘        │
│                                                                                 │
│  "Built for developers. Designed for fraud teams."                             │
│  [View API Docs]                                                                │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [FINAL CTA]                                                                    │
│  py-20, text-center, bg-surface                                                 │
│                                                                                 │
│  Ready to see FraudSense in action?                                             │
│  [Book a Demo]                                    [Start Free Lookup]           │
│                                                                                 │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  [FOOTER]                                                                       │
│  py-12, border-t border-border                                                  │
│                                                                                 │
│  FRAUDSENSE ZM                                                                  │
│  AI Fraud Intelligence Platform                                                 │
│  Lusaka, Zambia                                                                 │
│                                                                                 │
│  Platform    Solutions    Community    API    About                              │
│                                                                                 │
│  hello@fraudsense.zm                                                            │
│  Terms of Service    Privacy Policy    Documentation                            │
│                                                                                 │
│  © 2026 FraudSense ZM. All rights reserved.                                     │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Responsive Behavior

| Breakpoint | Changes |
|------------|---------|
| `lg` (1024px+) | Full layout as above |
| `md` (768px) | Platform pillars → 3+2 grid, lifecycle → 2x3 grid, pricing → stacked |
| `sm` (640px) | Hero → stacked, all grids → single column, nav → hamburger |

---

## Wireframe 2: / (Dashboard - Private App)

### Viewport: Desktop (1440px) - inside Layout (Sidebar + TopNav)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│ [TOPNAV - h-11, fixed]                                                          │
│ FRAUDSENSE ZM    [Search / Hunt bar ───────────────────────]  [LIVE] 14:22 [●] │
│                                                            [Bell] [User ▾]     │
├──────────┬──────────────────────────────────────────────────────────────────────┤
│          │                                                                      │
│ Sidebar  │  [HEADER]  Overview / Dashboard                        [Refresh]    │
│          │                                                                      │
│ OVERVIEW │  ┌────────────────────────────────────────────────────────────────┐  │
│ ●Dashboard│  │ KPI RAIL (6 cards, single row, equal width)                    │  │
│          │  │ ┌──────────┐┌──────────┐┌──────────┐┌──────────┐┌──────────┐   │  │
│ DETECTION│  │ │ 12,847   ││  3.2%    ││    24    ││    8     ││   142    │   │  │
│ Transactions│ │ Total    ││ Fraud    ││ Open     ││ Active   ││ Community│   │  │
│ Alerts [●]│  │ Txns     ││ Rate     ││ Alerts   ││ Cases    ││ Reports  │   │  │
│          │  │ +12%       ││ -0.4%    ││ +3       ││ +1       ││ +28      │   │  │
│ INVESTIG.│  │ └──────────┘└──────────┘└──────────┘└──────────┘└──────────┘   │  │
│ Cases    │  │ ┌──────────┐                                                    │  │
│ Entities │  │ │ 1.2s     │                                                    │  │
│          │  │ │ Avg Score│                                                    │  │
│ INTELL.  │  │ │ Time     │                                                    │  │
│Comm. Ops │  │ │ -0.3s    │                                                    │  │
│ Research │  │ └──────────┘                                                    │  │
│          │  └────────────────────────────────────────────────────────────────┘  │
│ ADMIN    │                                                                      │
│ Users    │  ┌──────────────────────────────┐ ┌──────────────────────────────┐   │
│ ML Models│  │ FRAUD TREND (line chart)     │ │ RISK DISTRIBUTION (donut)    │   │
│          │  │                              │ │                              │   │
│          │  │  ▲  Fraud                    │ │        ┌──────┐               │   │
│          │  │  │  ████                     │ │   Safe │      │ Critical     │   │
│          │  │  │  ██  ███                  │ │  ████  │  ██  │  ██          │   │
│          │  │  └──┴──┴──┴──┴──►           │ │        └──────┘               │   │
│          │  │     Mon  Tue  Wed  Thu  Fri  │ │  Safe: 62%  Low: 18%         │   │
│          │  │                              │ │  Med: 12%   High: 5%         │   │
│          │  │  [7d] [30d] [90d]            │ │  Critical: 3%                │   │
│          │  └──────────────────────────────┘ └──────────────────────────────┘   │
│          │                                                                      │
│          │  ┌──────────────────────────────┐ ┌──────────────────────────────┐   │
│          │  │ LIVE EVENT STREAM            │ │ MERCHANT RISK HEAT           │   │
│          │  │                              │ │                              │   │
│          │  │ 14:22:01 [HIGH] txn #48291   │ │ Provider       Risk  Volume  │   │
│          │  │         +26097XXXXXXX  K5,000│ │ ───────────────────────────── │   │
│          │  │ 14:21:58 [SAFE] txn #48290   │ │ MTN MoMo       ████  4,231   │   │
│          │  │         +26096XXXXXXX  K200  │ │ Airtel Money   ██    2,108   │   │
│          │  │ 14:21:55 [MED]  txn #48289   │ │ Zamtel         █     342     │   │
│          │  │         +26095XXXXXXX  K1,200│ │ Bank Transfer  ███   1,892   │   │
│          │  │ 14:21:52 [SAFE] txn #48288   │ │ Card           ██    1,456   │   │
│          │  │         ...                  │ │                              │   │
│          │  │ [auto-scroll] [pause on hover│ │                              │   │
│          │  └──────────────────────────────┘ └──────────────────────────────┘   │
│          │                                                                      │
│          │  ┌──────────┐ ┌──────────┐ ┌──────────┐                              │
│          │  │ ALERT    │ │ COMMUNITY│ │ SCREENSHOT│                              │
│          │  │ PRESSURE │ │ DB ACT.  │ │ OCR QUEUE │                              │
│          │  │          │ │          │ │           │                              │
│          │  │ 24 open  │ │ 28 new   │ │ 17 pending│                              │
│          │  │ ▲ 3      │ │ reports  │ │ annot.    │                              │
│          │  │ [→Alerts]│ │ [→Comm]  │ │ [→Ops]    │                              │
│          │  └──────────┘ └──────────┘ └──────────┘                              │
│          │                                                                      │
├──────────┴──────────────────────────────────────────────────────────────────────┤
│ Sidebar footer: All Systems Nominal │ v0.x                                      │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### Responsive Behavior

| Breakpoint | Changes |
|------------|---------|
| `lg` (1024px+) | Full layout as above |
| `md` (768px) | KPI rail → 3x2 grid, charts stack vertically, live stream full width |
| `sm` (640px) | Sidebar collapses to icons, KPI rail → 2x3 grid, all sections stack |

---

## Wireframe 3: /cases (Investigations)

### Viewport: Desktop (1440px) - inside Layout

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│ [TOPNAV]                                                                        │
├──────────┬──────────────────────────────────────────────────────────────────────┤
│          │                                                                      │
│ Sidebar  │  [HEADER]  Investigations / Cases                    [+ New Case]    │
│          │                                                                      │
│          │  ┌──────────────────────┐ ┌──────────────────────────────────────┐   │
│          │  │ CASE QUEUE (320px)   │ │ CASE WORKSPACE (flex-1)              │   │
│          │  │                      │ │                                      │   │
│          │  │ [Search cases...]    │ │ ┌──────────────────────────────────┐ │   │
│          │  │                      │ │ │ FRA-2026-0042                    │ │   │
│          │  │ Status: [All ▾]     │ │ │ Status: [In Progress ▾]  P1      │ │   │
│          │  │ Priority: [All ▾]   │ │ │ Assigned to: Analyst A           │ │   │
│          │  │ Assignee: [All ▾]   │ │ │ Created: 2026-04-30 09:14        │ │   │
│          │  │                      │ │ │ Linked Alerts: 3                 │ │   │
│          │  │ ─────────────────── │ │ │ Connected Entities: 5            │ │   │
│          │  │ ● FRA-2026-0042     │ │ └──────────────────────────────────┘ │   │
│          │  │   MoMo Sim Swap Ring│ │                                      │   │
│          │  │   P1 · In Progress  │ │ ┌──────────────────────────────────┐ │   │
│          │  │   2h ago            │ │ │ [Summary] [Notes] [Analysis]     │ │   │
│          │  ├──────────────────────┤ │ │ [Alerts] [Entities] [Timeline]   │ │   │
│          │  │ ○ FRA-2026-0041     │ │ ├──────────────────────────────────┤ │   │
│          │  │   Agent Fraud       │ │ │                                  │ │   │
│          │  │   P2 · New          │ │ │  Active tab content renders here │ │   │
│          │  │   4h ago            │ │ │                                  │ │   │
│          │  ├──────────────────────┤ │ │                                  │ │   │
│          │  │ ○ FRA-2026-0040     │ │ │                                  │ │   │
│          │  │   Account Takeover  │ │ │                                  │ │   │
│          │  │   P2 · New          │ │ │                                  │ │   │
│          │  │   6h ago            │ │ │                                  │ │   │
│          │  ├──────────────────────┤ │ │                                  │ │   │
│          │  │ ✓ FRA-2026-0039     │ │ │                                  │ │   │
│          │  │   Phishing Campaign │ │ │                                  │ │   │
│          │  │   P1 · Resolved     │ │ │                                  │ │   │
│          │  │   1d ago            │ │ │                                  │ │   │
│          │  └──────────────────────┘ │ └──────────────────────────────────┘ │   │
│          │                           │                                      │   │
│          │                           │  [Actions: Update Status] [Add Note] │   │
│          │                           │  [Link Alert] [Export Report]        │   │
│          │                           │                                      │   │
├──────────┴───────────────────────────┴──────────────────────────────────────┤   │
│                                                                              │   │
└──────────────────────────────────────────────────────────────────────────────┘   │
```

### Tab Content Details

#### Summary Tab
```
┌─────────────────────────────────────────────────────────────────┐
│ Description                                                     │
│ Multiple accounts accessed from same device with SIM swap       │
│ indicators. Linked to 3 phone numbers and 2 IP addresses.       │
│                                                                 │
│ ┌─────────────────────────────────────────────────────────────┐│
│ │ Case Metadata                                               ││
│ │ ID:        FRA-2026-0042                                    ││
│ │ Status:    In Progress                                      ││
│ │ Priority:  P1                                               ││
│ │ Assignee:  Analyst A                                        ││
│ │ Created:   2026-04-30 09:14                                 ││
│ │ Updated:   2026-04-30 14:22                                 ││
│ │ Source:    Auto-generated from alert cluster                ││
│ └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│ Linked Alerts (3)                                              │
│ ┌─────────────────────────────────────────────────────────────┐│
│ │ Alert ID  │ Type        │ Score │ Time        │ Status      ││
│ │ ALT-8291  │ Sim Swap    │ 92    │ 09:12       │ Linked      ││
│ │ ALT-8287  │ SIM Swap    │ 88    │ 09:10       │ Linked      ││
│ │ ALT-8284  │ Acct Takeov │ 85    │ 09:08       │ Linked      ││
│ └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

#### Analysis Tab
```
┌─────────────────────────────────────────────────────────────────┐
│ AI Analysis                                           [Re-run ▶]│
│                                                                 │
│ Confidence: 87%                                                 │
│                                                                 │
│ Pattern: Coordinated SIM Swap Network                           │
│                                                                 │
│ Findings:                                                       │
│ • 3 accounts accessed from same device fingerprint              │
│   Confidence: 94%                                               │
│ • Phone numbers share registration IP address                   │
│   Confidence: 89%                                               │
│ • Transaction timing suggests automated script                  │
│   Confidence: 76%                                               │
│ • Community DB match on 2 of 3 phone numbers                    │
│   Confidence: 91%                                               │
│                                                                 │
│ Recommended Actions:                                            │
│ 1. Freeze linked accounts                                       │
│ 2. Flag device fingerprint across platform                      │
│ 3. Report to mobile network operator                            │
│                                                                 │
│ [Export Analysis]                                               │
└─────────────────────────────────────────────────────────────────┘
```

#### Timeline Tab
```
┌─────────────────────────────────────────────────────────────────┐
│ Timeline                                                        │
│                                                                 │
│ 2026-04-30                                                      │
│                                                                 │
│ 14:22  Analyst A added note                                    │
│        "Confirmed SIM swap with MTN. Escalating to P1."        │
│                                                                 │
│ 14:15  Status changed: New → In Progress                        │
│        by Analyst A                                             │
│                                                                 │
│ 12:30  Alert ALT-8291 linked to case                            │
│        Auto-linked by clustering engine                         │
│                                                                 │
│ 12:30  Alert ALT-8287 linked to case                            │
│        Auto-linked by clustering engine                         │
│                                                                 │
│ 12:30  Alert ALT-8284 linked to case                            │
│        Auto-linked by clustering engine                         │
│                                                                 │
│ 12:28  Alert ALT-8284 generated                                 │
│        Score: 85, Type: Account Takeover                        │
│                                                                 │
│ 09:14  Case created                                              │
│        Auto-generated from alert cluster                        │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Wireframe 4: /entities (Entity Intelligence)

### Viewport: Desktop (1440px) - inside Layout

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│ [TOPNAV]                                                                        │
├──────────┬──────────────────────────────────────────────────────────────────────┤
│          │                                                                      │
│ Sidebar  │  [HEADER]  Investigations / Entities                                 │
│          │                                                                      │
│          │  ┌────────────────────────────────────────────────────────────────┐  │
│          │  │ SEARCH & FILTER                                                │  │
│          │  │ [Search phone, IP, device, email ────────────────]             │  │
│          │  │ [Type: All ▾]  [Risk: All ▾]  [Activity: All ▾]  [Search]     │  │
│          │  └────────────────────────────────────────────────────────────────┘  │
│          │                                                                      │
│          │  ┌────────────────────────────────────────────────────────────────┐  │
│          │  │ ENTITY TABLE                                                   │  │
│          │  │                                                                │  │
│          │  │ Entity ID       │ Type  │ Risk    │ Activity │ Last    │ Links │  │
│          │  │ ────────────────┼───────┼─────────┼──────────┼─────────┼───────│  │
│          │  │ ▶ +26097XXXXXXX │ Phone │ CRITICAL│ 47 txns  │ 2h ago  │  12   │  │
│          │  │   ┌──────────────────────────────────────────────────────────┐│  │
│          │  │   │ ENTITY DETAIL (expanded)                                 ││  │
│          │  │   │ ┌───────────────────────────┐ ┌────────────────────────┐││  │
│          │  │   │ │ Entity Card               │ │ Risk Score             │││  │
│          │  │   │ │ [CRITICAL] 📱 Phone       │ │ ████████████████░░ 87  │││  │
│          │  │   │ │ +26097XXXXXXX             │ │                        │││  │
│          │  │   │ │ Activity: 47 transactions │ │ Community Reports: 3  │││  │
│          │  │   │ │ Last Seen: 2 hours ago    │ │ Linked Cases: 2       │││  │
│          │  │   │ │ First Seen: 2026-03-15    │ │ Risk Factors:         │││  │
│          │  │   │ │ Connected Nodes: 12       │ │ • Verified scam number │││  │
│          │  │   │ └───────────────────────────┘ │ • High velocity       │││  │
│          │  │   │                               │ • Linked to 2 cases   │││  │
│          │  │   │ Relationships                 │                        │││  │
│          │  │   │ ┌────────────────────────────────────────────────────┐││  │
│          │  │   │ │ Connected To    │ Type         │ Entity    │ Risk  │││  │
│          │  │   │ │ acct_****4821   │ owns         │ Account   │ HIGH  │││  │
│          │  │   │ │ device_fp_**93a │ used_by      │ Device    │ HIGH  │││  │
│          │  │   │ │ 192.168.**.**   │ accessed_from│ IP        │ MED   │││  │
│          │  │   │ │ acct_****7723   │ linked_to    │ Account   │ CRIT  │││  │
│          │  │   │ │ acct_****1156   │ linked_to    │ Account   │ CRIT  │││  │
│          │  │   │ └────────────────────────────────────────────────────┘││  │
│          │  │   │                                                        ││  │
│          │  │   │ Suspicious Clusters                                    ││  │
│          │  │   │ ┌────────────────────────────────────────────────────┐││  │
│          │  │   │ │ Cluster A: 5 accounts, 2 devices, 1 IP │ RISK: HIGH│││  │
│          │  │   │ │ Cluster B: 3 accounts, 1 phone         │ RISK: MED │││  │
│          │  │   │ └────────────────────────────────────────────────────┘││  │
│          │  │   └────────────────────────────────────────────────────────┘│  │
│          │  ├────────────────────────────────────────────────────────────────┤  │
│          │  │ ▶ 192.168.XX.XX  │ IP    │ HIGH    │ 23 txns  │ 1d ago  │   8  │  │
│          │  │ ▶ device_fp_XX   │ Device│ HIGH    │ 31 txns  │ 3h ago  │  15  │  │
│          │  │ ▶ +26096XXXXXXX  │ Phone │ MEDIUM  │ 12 txns  │ 6h ago  │   4  │  │
│          │  │ ▶ acct_XXXXX     │ Account│ LOW    │ 3 txns   │ 2d ago  │   1  │  │
│          │  │ ...                                                    │  ...  │  │
│          │  └────────────────────────────────────────────────────────────────┘  │
│          │                                                                      │
│          │  [Showing 1-10 of 142 entities]  [< Prev] [1] [2] [3] [Next >]      │
│          │                                                                      │
├──────────┴──────────────────────────────────────────────────────────────────────┤
│                                                                                  │
└──────────────────────────────────────────────────────────────────────────────────┘
```

---

## Wireframe 5: /community-ops (Community Moderation)

### Viewport: Desktop (1440px) - inside Layout

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│ [TOPNAV]                                                                        │
├──────────┬──────────────────────────────────────────────────────────────────────┤
│          │                                                                      │
│ Sidebar  │  [HEADER]  Intelligence / Community Ops                              │
│          │                                                                      │
│          │  ┌──────────────────────────────┐ ┌────────────────────────────────┐ │
│          │  │ MODERATION QUEUE (380px)     │ │ REVIEW PANEL (flex-1)          │ │
│          │  │                              │ │                                │ │
│          │  │ Status: [Pending ▾]         │ │ ┌────────────────────────────┐ │ │
│          │  │ Type: [All ▾]               │ │ │ Report Detail              │ │ │
│          │  │ Priority: [All ▾]           │ │ │                            │ │ │
│          │  │                              │ │ │ Report #:  RPT-2026-8947   │ │ │
│          │  │ ─────────────────────────── │ │ │ Phone:     +26097XXXXXXX   │ │ │
│          │  │                              │ │ │ Category:  [Scam ▾]        │ │ │
│          │  │ ● RPT-8947  [12 verif.]     │ │ │ Reported:  2026-04-30 11:32│ │ │
│          │  │   MoMo scam                 │ │ │ Reporter:  user_****23     │ │ │
│          │  │   +26097XXXXXXX             │ │ │ Verifications: 12          │ │ │
│          │  │   2h ago                    │ │ │                            │ │ │
│          │  ├──────────────────────────────┤ │ ├────────────────────────────┤ │ │
│          │  │ ● RPT-8946  [8 verif.]      │ │ │ Evidence Preview           │ │ │
│          │  │   Fake agent                │ │ │                            │ │ │
│          │  │   +26096XXXXXXX             │ │ │ [Screenshot thumbnail]     │ │ │
│          │  │   4h ago                    │ │ │ [Screenshot thumbnail]     │ │ │
│          │  ├──────────────────────────────┤ │ │                            │ │ │
│          │  │ ● RPT-8945  [5 verif.]      │ │ │ Description:               │ │ │
│          │  │   SIM swap                  │ │ │ "This number impersonates  │ │ │
│          │  │   +26095XXXXXXX             │ │ │ MTN agents asking for PIN" │ │ │
│          │  │   6h ago                    │ │ │                            │ │ │
│          │  ├──────────────────────────────┤ │ ├────────────────────────────┤ │ │
│          │  │ ○ RPT-8944  [2 verif.]      │ │ │ Notes + Decision           │ │ │
│          │  │   Phishing link             │ │ │                            │ │ │
│          │  │   +26097XXXXXXX             │ │ │ [Verify ✓] [Reject ✗]      │ │ │
│          │  │   8h ago                    │ │ │                            │ │ │
│          │  ├──────────────────────────────┤ │ │ Category: [Scam ▾]         │ │ │
│          │  │ ✓ RPT-8943  [Verified]      │ │ │ Subcategory: [Impersonation]│ │ │
│          │  │   Confirmed fraud           │ │ │                            │ │ │
│          │  │   1d ago                    │ │ │ Internal Notes:            │ │ │
│          │  │                              │ │ │ [Add notes here...]        │ │ │
│          │  │                              │ │ │                            │ │ │
│          │  │                              │ │ │ [Submit Decision]          │ │ │
│          │  │                              │ │ └────────────────────────────┘ │ │
│          │  │                              │ │                                │ │
│          │  │                              │ │                                │ │
│          │  └──────────────────────────────┘ └────────────────────────────────┘ │
│          │                                                                      │
│          │  ┌────────────────────────────────────────────────────────────────┐  │
│          │  │ API KEY ACTIVITY                                               │  │
│          │  │                                                                │  │
│          │  │ Business        │ Key ID    │ Hits/Day │ Status │ Last Active  │  │
│          │  │ ────────────────┼───────────┼──────────┼────────┼──────────────│  │
│          │  │ FintechCo       │ fk_***82a │   1,247  │ Active │ 2 min ago    │  │
│          │  │ MoMoPartner     │ fk_***41c │     892  │ Active │ 15 min ago   │  │
│          │  │ BankXYZ         │ fk_***73d │     456  │ Active │ 1h ago       │  │
│          │  │ TestOrg         │ fk_***99e │       0  │ Paused │ 3 days ago   │  │
│          │  └────────────────────────────────────────────────────────────────┘  │
│          │                                                                      │
│          │  [Actions: Generate New Key] [Revoke Selected] [Export Usage]        │
│          │                                                                      │
├──────────┴──────────────────────────────────────────────────────────────────────┤
│                                                                                  │
└──────────────────────────────────────────────────────────────────────────────────┘
```

---

## Interaction Notes (All Pages)

### Common Patterns

| Pattern | Behavior |
|---------|----------|
| **Row expansion** | Click row header → expand detail panel below with `ring-1 ring-fraud` highlight |
| **Filter pills** | Click to toggle, active = `bg-fraud text-white`, multi-select allowed |
| **Table sorting** | Click column header → cycle: asc → desc → none |
| **Search** | Debounced 300ms, clear button on focus, results filter in place |
| **Pagination** | `[< Prev] [1] [2] [3] [...] [Next >]` with "Showing X-Y of Z" |
| **Loading state** | `<PageLoader />` for full page, inline spinner for partial |
| **Error state** | Inline error banner with retry action |
| **Empty state** | Illustration + "No results" + action CTA |
| **Toast notifications** | Top-right, auto-dismiss 5s, manual close, action-linked |

### Keyboard Shortcuts (Private App)

| Shortcut | Action |
|----------|--------|
| `Ctrl+K` | Focus search/hunt bar |
| `Esc` | Close modal, deselect row, clear filters |
| `Ctrl+N` | New case (on /cases) |
| `J` / `K` | Navigate up/down in queue (on alerts, cases, community-ops) |
| `Enter` | Open selected item |
| `Ctrl+Enter` | Submit form |
