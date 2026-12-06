> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# UI Specification — JobShield ("Calm Telemetry / Editorial Trust")

## 1. Visual Philosophy & Eye Comfort
JobShield serves anxious job seekers and technical reviewers. The interface MUST prioritize **low visual fatigue, clear hierarchy, and progressive disclosure**:
- **Default Soft Light Theme** (warm slate, no harsh pure-white glare):
  - Canvas: `#F8FAFC`
  - Card Surface: `#FFFFFF`
  - Subtle Surface: `#F1F5F9`
  - Primary Text: `#0F172A`
  - Muted Text: `#475569`
  - Hairline Border: `#E2E8F0`
  - Brand Accent (Trust Indigo/Slate): `#3B5BDB` (subtle, non-neon)
- **Optional Low-Glare Slate Dark Theme** (never `#000000` pure black):
  - Canvas: `#0B1120`
  - Card Surface: `#131C31`
  - Subtle Surface: `#1A2640`
  - Primary Text: `#E2E8F0`
  - Muted Text: `#94A3B8`
  - Hairline Border: `#1E293B`
- **Semantic Risk Colors (aligned strictly to `derive_risk_label` thresholds `0–29`, `30–60`, `61–100`):**
  - Low (`0–29`): `#0F9D7A` / `#10B981` (calm teal/emerald)
  - Medium (`30–60`): `#D97706` / `#F59E0B` (warm amber)
  - High (`61–100`): `#DC2626` / `#EF4444` (muted coral-red)

## 2. Typography
- Headings / Display: `'Plus Jakarta Sans', sans-serif`
- Body UI: `'Inter', sans-serif`
- Domains, hashes, scores, timestamps, JSON: `'JetBrains Mono', monospace`

## 3. Layout & Progressive Disclosure
1. **Top Bar:** Shield mark, JobShield title, `"How it works"` toggle, and Light/Dark theme switcher (no demo badges or clutter).
2. **Focused Input Card:** Single clean textarea, collapsible `"Know their official website or social pages? (optional)"` drawer (`Official Website`, `LinkedIn`, `Instagram`, `X / Twitter`), and `"Analyze Posting"` primary button.
3. **Interactive Company Confirmation Card (Phase A → Phase B Gate):** Appears when web discovery surfaces candidate profiles for the extracted company. Groups candidates into **Official Website**, **LinkedIn**, **Instagram**, and **X / Twitter** with web-discovered items unchecked by default, user-provided items pre-checked, inline custom addition, `"Confirm Selected & Continue Verification"`, and `"None of these match — Skip & Continue"`.
4. **Animated Pipeline Stepper:** 4 calm stages (`1. Extract Claims` → `2. Pattern Scan` → `3. Live Verification Tools` → `4. Deterministic Score`) with pulsing active indicator, elapsed ms badges, and live tool status chips.
5. **Partial Deterministic Mode Banner:** Calm amber notice shown when `analysis_mode === "partial_deterministic"`, clearly stating that LLM inference was offline and results come from deterministic heuristic extraction, live WHOIS, confirmed-domain similarity, and keyword rules.
6. **Verdict + Deterministic Score Ledger:**
   - Smooth animated semicircular gauge (`0–100`) with exact tick marks at `30` and `60`.
   - Adjacent **Deterministic Score Ledger** listing every rule that added points + `"Code-scored"` badge.
   - Plain-English explanation + `"Copy Report"` action + honest disclaimer.
7. **Company & Role Snapshot Card (`RoleCompanySnapshot.tsx`):** Placed directly beneath the Verdict card, giving a LinkedIn-style peek into:
   - Verified Company status badge (`Verified Company`, `Domain Mismatch`, `Confirmed Profile`, or `Unverified Company`) + WHOIS domain age + confirmed social icon links.
   - Live `"Actively Hiring · N open roles"` emerald pill (or `"Hiring footprint unverified"`) + official board role-match indicator.
   - 4-tile Role Overview strip (`Role`, `Location & Mode`, `Type & Level`, `Stated Compensation` + annualized estimate).
   - Two-column peek cards: **Live Open Roles** (clickable ATS/official openings) and **Public Salary & Market References**.
8. **Extracted Claims Strip & Grounded Evidence:** Scannable badges for Company, Domain/Email, Salary, Work Mode, Contact Channel, and RiskFlags, followed by quoted evidence bullets.
9. **"Inspect the Agent's Work" Workbench:** Structured visual cards for **Confirmed Company Profiles** (Official Site, LinkedIn, Instagram, X), WHOIS Records, Domain Similarity comparison, Red-Flag Pattern Scan, Web Reviews/Complaints, Cleaned Agent Summary (Markdown stripped), and an optional `"Raw JSON"` drawer.
10. **Hidden Footer Demo Drawer:** Low-profile `"Developer sample snapshots"` toggle in the footer, collapsed by default, revealing the 6 cached demo buttons only when clicked.

## 4. Motion Spec
- Card entrance: `fadeSlideUp` `260ms cubic-bezier(0.22, 1, 0.36, 1)`.
- Gauge arc & progress bars: `700ms cubic-bezier(0.22, 1, 0.36, 1)`.
- Active pipeline node: gentle `2s` opacity/ring pulse (no frantic spinners).
- MUST honor `@media (prefers-reduced-motion: reduce)`.
