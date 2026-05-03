# FraudSense ZM - Visual Design System

## 1. Design Tokens

### 1.1 Color Palette

#### Base Colors

| Token | Hex | Usage | Current Tailwind Key |
|-------|-----|-------|---------------------|
| `--void` | `#060E1A` | Page background, deepest surface | `black` |
| `--surface` | `#071120` | Secondary backgrounds, panels | `surface` |
| `--elevated` | `#0F2035` | Elevated surfaces, inputs, hover | `elevated` |
| `--card` | `#0D1B2E` | Card backgrounds, table rows | `card` |
| `--card-header` | `#09172A` | Card headers, form inputs | `card-header` |

#### Border Colors

| Token | Hex | Usage | Current Tailwind Key |
|-------|-----|-------|---------------------|
| `--border` | `#1E3A5F` | Primary borders, panel edges | `border` |
| `--border-subtle` | `#112233` | Table row dividers, subtle lines | `border-subtle` |
| `--border-focus` | `#00B4D8` | Focus ring, active state | `accent` |

#### Signal Colors

| Token | Hex | Usage | Current Tailwind Key |
|-------|-----|-------|---------------------|
| `--fraud` | `#EF4444` | Critical risk, danger actions, fraud indicators | `fraud` |
| `--warning` | `#F59E0B` | Medium risk, caution states | `warning` |
| `--safe` | `#10B981` | Low risk, success, confirmed safe | `safe` |
| `--info` | `#3B82F6` | Informational, links, neutral alerts | `info` |
| `--accent` | `#00B4D8` | Brand accent, active states, primary CTAs (public) | `accent` |
| `--accent-dim` | `#0077A8` | Dimmed accent, secondary highlights | `accent-dim` |

#### Text Colors

| Token | Hex | Usage | Current Tailwind Key |
|-------|-----|-------|---------------------|
| `--text-primary` | `#E2E8F0` | Headings, primary content | `text-primary` |
| `--text-secondary` | `#94A3B8` | Secondary text, labels, meta | `text-secondary` |
| `--text-muted` | `#4A6380` | Placeholder, disabled, tertiary | `text-muted` |
| `--text-inverse` | `#060E1A` | Text on light backgrounds (public sections) | - |

#### Additional Hardcoded Colors (to formalize into tokens)

| Current Hex | Suggested Token | Usage |
|-------------|----------------|-------|
| `#FF5722` | `--risk-escalated` | Escalated state, high-risk variant |
| `#E8192C` | `--fraud-deep` | Deep fraud red (alternative) |
| `#00CC6A` | `--safe-bright` | Bright safe indicator |
| `#FFB300` | `--warning-bright` | Bright warning for scores |
| `#9C27B0` | `--status-pending` | Pending evidence status |
| `#1565C0` | `--metric-blue` | Precision/recall metrics |

### 1.2 Typography

#### Font Families

| Role | Font Stack | Current Usage |
|------|-----------|---------------|
| **Display** | `Anton, sans-serif` | Hero headlines, large numbers, KPIs |
| **Body** | `Montserrat, system-ui, sans-serif` | Body text, labels, descriptions |
| **Mono** | `JetBrains Mono, SF Mono, Fira Code, monospace` | Data values, IDs, scores, technical labels |

#### Type Scale (Public Site)

| Level | Size | Weight | Line Height | Usage |
|-------|------|--------|-------------|-------|
| H1 | 56px / 3.5rem | 400 (Anton) | 1.1 | Hero headline |
| H2 | 40px / 2.5rem | 400 (Anton) | 1.2 | Section titles |
| H3 | 28px / 1.75rem | 600 (Montserrat) | 1.3 | Subsection titles |
| H4 | 22px / 1.375rem | 600 (Montserrat) | 1.3 | Card titles |
| Body | 16px / 1rem | 400 (Montserrat) | 1.6 | Paragraph text |
| Small | 14px / 0.875rem | 400 (Montserrat) | 1.5 | Secondary text |
| Caption | 12px / 0.75rem | 500 (Montserrat) | 1.4 | Labels, meta |
| Mono | 14px / 0.875rem | 400 (Mono) | 1.5 | Data values, code |

#### Type Scale (Private App)

| Level | Size | Weight | Line Height | Usage |
|-------|------|--------|-------------|-------|
| Page Title | 18px / 1.125rem | 600 (Montserrat) | 1.3 | Header component |
| H3 | 16px / 1rem | 600 (Montserrat) | 1.4 | Section headers |
| H4 | 14px / 0.875rem | 600 (Montserrat) | 1.4 | Card titles, panel headers |
| Body | 14px / 0.875rem | 400 (Montserrat) | 1.5 | Table content, forms |
| Small | 13px / 0.8125rem | 400 (Montserrat) | 1.4 | Labels, secondary |
| Mono | 12px / 0.75rem | 400 (Mono) | 1.4 | IDs, scores, data |
| Caption | 11px / 0.6875rem | 500 (Montserrat) | 1.3 | Uppercase labels, badges |

#### Type Conventions

- **Public site:** More whitespace, larger type, Anton for impact
- **Private app:** Compact, dense, mono for data, uppercase labels for structure
- **Never mix display serif in private app** - keep it operational
- **All uppercase labels:** use `tracking-wider` or `tracking-widest`, never bold

### 1.3 Spacing

Base unit: `4px`

| Token | Value | Usage |
|-------|-------|-------|
| `xs` | 4px | Tight spacing, inline elements |
| `sm` | 8px | Related element spacing |
| `md` | 16px | Default component padding |
| `lg` | 24px | Section spacing |
| `xl` | 32px | Major section gaps |
| `2xl` | 48px | Public site section spacing |
| `3xl` | 64px | Public site hero spacing |

#### Public Site Spacing Rhythm
- Section padding: `py-20` (80px)
- Container max-width: `max-w-7xl` (1280px)
- Grid gaps: `gap-8` (32px)

#### Private App Spacing Rhythm
- Panel padding: `p-4` (16px)
- Table cell padding: `px-3 py-2` (12px x 8px)
- Section gaps: `space-y-4` (16px)
- Sidebar width: `196px` (fixed)
- TopNav height: `44px` (h-11, fixed)

### 1.4 Border Radius

| Token | Value | Usage |
|-------|-------|-------|
| `none` | 0px | Panels, tables, hard-edged app UI |
| `sm` | 2px | Badges, small tags |
| `md` | 4px | Inputs, buttons, cards |
| `lg` | 8px | Modals, large cards (public only) |

**Rule:** Private app uses `rounded-none` or `rounded-sm` exclusively. Public site can use up to `rounded-lg`.

### 1.5 Shadows

| Token | Value | Usage |
|-------|-------|-------|
| `none` | - | Default, flat surfaces |
| `panel` | `0 1px 3px rgba(0,0,0,0.3)` | Panel elevation |
| `elevated` | `0 4px 12px rgba(0,0,0,0.4)` | Dropdowns, modals |
| `glow-fraud` | `0 0 12px rgba(239,68,68,0.3)` | Fraud state emphasis |
| `glow-safe` | `0 0 12px rgba(16,185,129,0.3)` | Safe state emphasis |

### 1.6 Motion

| Token | Duration | Easing | Usage |
|-------|----------|--------|-------|
| `instant` | 0ms | - | State changes, filters |
| `fast` | 150ms | `ease-out` | Hover, focus |
| `normal` | 200ms | `ease-out` | Panel expand/collapse |
| `slow` | 300ms | `ease-in-out` | Page transitions, modals |
| `none` | - | - | Disable all animation (accessibility) |

**Rules:**
- No bounce or spring animations
- No decorative spinning or bouncing
- All motion is purposeful: state change, reveal, feedback
- `fade-in` class (0.2s ease-out) for page entrance - keep this

### 1.7 Z-Index Scale

| Level | Value | Usage |
|-------|-------|-------|
| `base` | 0 | Default |
| `dropdown` | 10 | Dropdowns, popovers |
| `sticky` | 20 | Sticky headers, filter rails |
| `overlay` | 30 | Side panels, slide-overs |
| `modal` | 50 | Modals, dialogs |
| `toast` | 60 | Notifications, toasts |
| `nav` | 100 | TopNav, mobile nav |

## 2. Component Patterns

### 2.1 Panel System

The `.so-panel` class is the foundational building block.

```css
.so-panel {
  background: #0D1B2E;
  border: 1px solid #1E3A5F;
}

.so-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid #1E3A5F;
}

.so-panel-title {
  font-size: 11px;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: #94A3B8;
}
```

**Panel Variants:**

| Variant | Border | Background | Usage |
|---------|--------|------------|-------|
| Default | `--border` | `--card` | Standard panels |
| Fraud | `--fraud` (left border 3px) | `--card` | Fraud-related panels |
| Warning | `--warning` (left border 3px) | `--card` | Caution panels |
| Safe | `--safe` (left border 3px) | `--card` | Confirmed/clean panels |
| Active | `--accent` (ring 1px) | `--elevated` | Selected/active state |

### 2.2 Table System

`.so-table-row` is the base row class.

**Structure:**
```
┌─────────────────────────────────────────────┐
│ .so-panel-header (optional)                  │
│ [Panel Title]            [Actions]           │
├─────────────────────────────────────────────┤
│ .so-table-row (header)                       │
│ COL  │ COL  │ COL  │ COL  │ COL  │ [→]       │
├────────┼──────┼──────┼──────┼──────┼─────────┤
│ .so-table-row (data, hover:bg-elevated)      │
│ data │ data │ data │ data │ data │ [→]       │
│ .so-table-row (data, hover:bg-elevated)      │
│ data │ data │ data │ data │ data │ [→]       │
└─────────────────────────────────────────────┘
```

**Conventions:**
- Header: `text-muted uppercase tracking-wider text-[11px]`
- Row hover: `hover:bg-elevated transition-colors`
- Expanded row: `ring-1 ring-fraud` on the row
- Cell alignment: left for text, right for numbers, center for badges
- Density: `px-3 py-2` (compact), `px-4 py-3` (comfortable)

### 2.3 Badge System

#### RiskBadge

| Level | Color | Background | Usage |
|-------|-------|------------|-------|
| Critical | `--fraud` | `rgba(239,68,68,0.15)` | Score 80-100 |
| High | `#FF5722` | `rgba(255,87,34,0.15)` | Score 60-79 |
| Medium | `--warning` | `rgba(245,158,11,0.15)` | Score 40-59 |
| Low | `--safe` | `rgba(16,185,129,0.15)` | Score 0-39 |

**Structure:** `rounded-sm px-2 py-0.5 text-[11px] font-medium uppercase tracking-wider`

#### Status Badges

| Status | Color | Usage |
|--------|-------|-------|
| Active/Loaded | `--safe` | Model loaded, user active |
| Pending | `--status-pending` (#9C27B0) | Pending evidence, pending review |
| Resolved | `--safe` | Case resolved, alert dismissed |
| Escalated | `--fraud` | Case escalated |
| Suspended | `--text-muted` | User suspended |

### 2.4 Button System

#### Primary (Public Site)
- Background: `--fraud` (CTA) or `--accent` (brand action)
- Text: white
- Padding: `px-6 py-3`
- Radius: `rounded-md`
- Hover: darken 10%

#### Secondary (Public Site)
- Border: `--border`
- Text: `--text-primary`
- Background: transparent
- Padding: `px-6 py-3`
- Radius: `rounded-md`
- Hover: `bg-elevated`

#### App Primary
- Background: `--fraud`
- Text: white
- Padding: `px-3 py-1.5`
- Radius: `rounded-sm`
- Font: `text-sm font-medium`

#### App Secondary
- Background: `--elevated`
- Border: `--border`
- Text: `--text-primary`
- Padding: `px-3 py-1.5`
- Radius: `rounded-sm`

#### App Ghost
- Background: transparent
- Text: `--text-secondary`
- Padding: `px-2 py-1`
- Hover: `bg-elevated`
- Use for: filter pills, inline actions

### 2.5 Filter Pill System

```
[ All ] [ Critical ] [ High ] [ Medium ] [ Low ]
```

- Inactive: `bg-elevated text-text-muted hover:text-text-primary border border-border-subtle`
- Active: `bg-fraud text-white border-fraud`
- Size: `px-3 py-1 text-xs font-medium rounded-sm`

### 2.6 Input System

- Background: `--card-header`
- Border: `--border`
- Focus: `border-accent ring-1 ring-accent`
- Padding: `px-3 py-2`
- Radius: `rounded-sm`
- Label: `text-xs uppercase tracking-wider text-text-muted mb-1`
- Placeholder: `text-text-muted`

### 2.7 ScoreBar

Horizontal progress bar with color thresholding:
- 0-39: green (`--safe`)
- 40-59: amber (`--warning`)
- 60-79: orange (`--risk-escalated`)
- 80-100: red (`--fraud`)

Height: `h-2`
Background: `--elevated`
Radius: `rounded-full`

## 3. Texture & Overlay System

### 3.1 Gridlines

Subtle background grid for depth:
```css
background-image:
  linear-gradient(rgba(30, 58, 95, 0.1) 1px, transparent 1px),
  linear-gradient(90deg, rgba(30, 58, 95, 0.1) 1px, transparent 1px);
background-size: 40px 40px;
```

Use on: hero backgrounds, dashboard background, section dividers.

### 3.2 Radar / Scan Line Overlay

Optional animated overlay for hero or command center feel:
```css
background: linear-gradient(
  180deg,
  transparent 0%,
  rgba(0, 180, 216, 0.03) 50%,
  transparent 100%
);
animation: scan 8s linear infinite;
```

Use sparingly - only on hero or dashboard background.

### 3.3 Node Pattern

For entity/network visualizations:
- Dots at intersection points
- Lines connecting related nodes
- Opacity: 0.1-0.2
- Color: `--border` or `--accent-dim`

### 3.4 Data Strip Motif

Horizontal band with repeating technical text:
```
SCORING_ACTIVE │ ENTITIES_TRACKED: 14,203 │ COMMUNITY_REPORTS: 8,947 │ MODELS_LOADED: 3
```

Use as: section divider, footer accent, dashboard top bar.

## 4. Public vs Private Visual Differentiation

| Aspect | Public Site | Private App |
|--------|-------------|-------------|
| **Type scale** | Large, display serif (Anton) | Compact, sans + mono |
| **Whitespace** | Generous (`py-20`, `gap-8`) | Tight (`p-4`, `space-y-4`) |
| **Contrast** | High sectional contrast | Consistent dark throughout |
| **Radius** | Up to `rounded-lg` | `rounded-none` to `rounded-sm` |
| **Motion** | Section reveals, smooth scroll | Instant, purposeful only |
| **Texture** | Gridlines, subtle overlays | Flat, grid-free (except data viz) |
| **CTAs** | Large, colored, prominent | Small, functional, contextual |
| **Layout** | Centered, max-width containers | Full-width, edge-to-edge |
| **Nav** | Top horizontal bar | Left sidebar + top bar |
| **Data display** | Summary stats, infographics | Dense tables, expandable rows |
| **Language** | Storytelling, narrative | Labels, values, status |

## 5. Accessibility Requirements

- Minimum contrast ratio: 4.5:1 for text, 3:1 for UI elements
- Focus states: visible `ring-2 ring-accent` on all interactive elements
- `prefers-reduced-motion`: disable all non-essential animations
- Color is never the sole indicator - always pair with text/icon
- Mono font must be legible at 12px minimum

## 6. Token Migration Plan

### Current → Target Mapping

| Current (Tailwind) | Target (CSS Variable) | Notes |
|--------------------|----------------------|-------|
| `bg-black` | `var(--void)` | Rename in tailwind.config |
| `bg-surface` | `var(--surface)` | Already named correctly |
| `bg-elevated` | `var(--elevated)` | Already named correctly |
| `bg-card` | `var(--card)` | Already named correctly |
| `text-text-primary` | `var(--text-primary)` | Already named correctly |
| `border-border` | `var(--border)` | Already named correctly |
| `text-fraud` / `bg-fraud` | `var(--fraud)` | Already named correctly |

### Hardcoded → Token Migration Priority

1. `#FF5722` → add `--risk-escalated` (used in HIGH risk, escalated)
2. `#9C27B0` → add `--status-pending` (used for pending_evidence)
3. `#1565C0` → add `--metric-blue` (used for precision/recall)
4. `#00CC6A` → add `--safe-bright` (ScoreBar threshold)
5. `#FFB300` → add `--warning-bright` (score coloring)

### Implementation Location

All tokens should live in:
1. `frontend/tailwind.config.js` - for Tailwind utility classes
2. `frontend/src/index.css` - as CSS custom properties (`:root {}`)

This dual system allows both `className="bg-fraud"` and `style={{ color: 'var(--fraud)' }}`.
