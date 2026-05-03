# FraudSense ZM - Public Sitemap

## URL Structure

```
/                         → Redirect to /community (unauthenticated)
/community                → Public enterprise site (main marketing + lookup)
/community#platform       → Platform section (anchor)
/community#solutions      → Solutions / use cases (anchor)
/community#lookup         → Free number lookup (anchor)
/community#api            → API & pricing (anchor)
/community#about          → About / research (anchor)

/login                    → Analyst authentication gate
```

## Page: /community (Single-Page Enterprise Site)

### Section Order & Purpose

| # | Section | ID Anchor | Purpose | Priority |
|---|---------|-----------|---------|----------|
| 1 | **Navigation Bar** | - | Brand, nav links, CTAs (Book Demo, Login) | Critical |
| 2 | **Hero** | - | Value prop, audience, dual CTAs, trust strip | Critical |
| 3 | **Platform Overview** | `#platform` | "One Platform. Five Fraud Signals." - 5-panel product pillars | Critical |
| 4 | **Fraud Lifecycle** | - | Horizontal stepped flow showing end-to-end capability | High |
| 5 | **Product Pillars** | - | Deep dive into each capability block | High |
| 6 | **Industry Use Cases** | `#solutions` | Banks, MoMo, Fintechs, Payment Processors, Marketplaces | High |
| 7 | **Community Intelligence** | - | Public DB story, free lookup preview, verification flow | Critical |
| 8 | **Screenshot Intelligence** | - | Unique differentiator - OCR → retraining loop | High |
| 9 | **Trust & Proof** | - | Credibility markers, built-for-Africa messaging | Medium |
| 10 | **API & Pricing** | `#api` | Tiers, API example, enterprise CTA | High |
| 11 | **Footer** | - | Links, contact, legal, social | Required |

### Navigation Bar Items

| Label | Target | Type |
|-------|--------|------|
| Platform | `#platform` | Anchor scroll |
| Solutions | `#solutions` | Anchor scroll |
| Community Lookup | `#lookup` | Anchor scroll |
| API & Pricing | `#api` | Anchor scroll |
| About / Research | `#about` | Anchor scroll |
| **Book a Demo** | External link / mailto | Primary CTA button |
| **Login** | `/login` | Secondary CTA button |

### Detailed Section Specs

#### 1. Navigation Bar
- Fixed top, glassmorphism on scroll
- Left: FraudSense ZM wordmark
- Center: nav links (anchor-based)
- Right: Book a Demo (fraud red), Login (outline)

#### 2. Hero
```
┌─────────────────────────────────────────────────────────┐
│ [HEADLINE]                                               │
│ AI Fraud Intelligence for Mobile Money,                  │
│ Fintech, and Banks in Africa                             │
│                                                          │
│ [SUBHEAD]                                                │
│ Detect fraud in real time, investigate linked entities,  │
│ and turn public scam intelligence into operational       │
│ decisions.                                               │
│                                                          │
│ [Book a Demo]  [Try Free Number Lookup]                  │
│                                                          │
│ ─── Real-time scoring  │  Community-verified intelligence│
│ ─── Analyst workflow   │  Screenshot-based retraining    │
│                                                          │
│                              [Stylized platform preview] │
│                              [Layered UI composition]    │
│                              [Radar/grid overlay]        │
└─────────────────────────────────────────────────────────┘
```

#### 3. Platform Overview - "One Platform. Five Fraud Signals."
5 panels in a horizontal grid (responsive: 3+2 on tablet, stacked on mobile):

| Panel | Title | Subtitle | Links To |
|-------|-------|----------|----------|
| 1 | Community Intelligence | Public scam reports, verified by analysts | Community section |
| 2 | Real-Time Scoring | Sub-second risk decisions with explainable reasons | Product pillar |
| 3 | Alerts & Cases | Triage, investigate, resolve - analyst workflow | Product pillar |
| 4 | Entity Graphs | Map linked accounts, devices, IPs, behavior | Product pillar |
| 5 | Screenshot Intelligence | OCR evidence → retraining loop | Screenshot section |

#### 4. Fraud Lifecycle
Horizontal stepped flow (6 stages):

```
[Community Signal] → [Transaction Scoring] → [Alert Generation]
        ↓                      ↓                      ↓
[Investigation Case] → [Entity Network Expansion] → [Retraining Loop]
```

Each step: icon + label + 1-line description + arrow connector.

#### 5. Product Pillars (Detail Blocks)
Each block has: title, narrative paragraph, 3-4 bullets, visual/diagram.

| Pillar | Narrative Focus |
|--------|----------------|
| Real-Time Fraud Detection | Sub-second scoring, explainable AI, risk factors |
| Community Scam Intelligence | Crowdsourced + moderated, Zambia-first database |
| Investigation & Case Management | Full workflow from alert to resolution |
| Entity Relationship Analysis | Graph-based detection of fraud networks |
| Screenshot OCR & Continuous Learning | Real evidence → model improvement loop |

#### 6. Industry Use Cases
Tabbed or card layout by buyer type:

| Buyer | Problem | FraudSense Fit | Output |
|-------|---------|----------------|--------|
| Banks | Account takeover, mule detection | Real-time scoring + entity graphs | Blocked fraud, compliance reports |
| Mobile Money | SIM swap, agent fraud, social engineering | Community DB + real-time API | Fewer successful scams |
| Fintechs / Lenders | Application fraud, synthetic identity | Entity graphs + screenshot analysis | Lower NPL from fraud |
| Payment Processors | Chargeback fraud, merchant risk | Alert pipeline + case management | Reduced loss ratio |
| Marketplaces | Fake sellers, triangulation fraud | Community intelligence + entity links | Safer marketplace |

#### 7. Community Intelligence Section
```
┌─────────────────────────────────────────────────────────┐
│ "The community layer that powers the enterprise layer"   │
│                                                          │
│ [Quick lookup input] [Search button]                     │
│                                                          │
│ How it works:                                            │
│ 1. Public reports submitted                              │
│ 2. Analyst moderation & verification                     │
│ 3. Fraud categorization                                  │
│ 4. API access for businesses                             │
│ 5. Verified scams boost enterprise scoring               │
│                                                          │
│ Stats strip: [Reports] [Verified] [Categories] [API hits]│
└─────────────────────────────────────────────────────────┘
```

#### 8. Screenshot Intelligence Section
```
┌─────────────────────────────────────────────────────────┐
│ "Train on real evidence, not just synthetic patterns"    │
│                                                          │
│ Flow diagram:                                            │
│ [Upload] → [OCR Extract] → [Analyst Confirm] → [Retrain]│
│                                                          │
│ Why it matters:                                          │
│ • Real fraud patterns, not simulated data                │
│ • Analyst-verified labels                                │
│ • Continuous model improvement                           │
│ • Africa-specific fraud typologies                       │
└─────────────────────────────────────────────────────────┘
```

#### 9. Trust & Proof
Proof-style modules (replaceable with logos later):

- "Built for Zambia and African payment patterns"
- "Analyst-reviewed public scam reports"
- "Explainable risk decisions"
- "Structured case workflows"
- "Graph-based network detection"

#### 10. API & Pricing
3-tier grid + API example + enterprise CTA:

| Tier | Audience | Key Features |
|------|----------|-------------|
| Free | Individuals / researchers | Lookup, submit reports, basic stats |
| Business | Fintechs, MoMo, banks | API access, real-time scoring, webhooks |
| Enterprise | Large institutions | Dedicated instance, custom models, SLA |

API example block showing a sample request/response.

#### 11. Footer
```
┌─────────────────────────────────────────────────────────┐
│ FraudSense ZM                                           │
│ AI Fraud Intelligence Platform                          │
│                                                          │
│ Platform │ Solutions │ Community │ API │ About           │
│                                                          │
│ Contact: hello@fraudsense.zm                             │
│ Lusaka, Zambia                                          │
│                                                          │
│ Terms │ Privacy │ Documentation                          │
│ © 2026 FraudSense ZM                                    │
└─────────────────────────────────────────────────────────┘
```

## Future Pages (Phase 2)

| Page | URL | Purpose |
|------|-----|---------|
| Documentation | `/docs` | API reference, integration guides |
| Case Studies | `/case-studies` | Customer success stories |
| Blog / Research | `/research` | Fraud analysis, threat intelligence |
| Status Page | `/status` | Platform uptime, incident history |
| Contact / Sales | `/contact` | Enterprise inquiry form |
