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
2. **Guided 3-Step Journey (`JourneySteps.tsx`):** Icon-driven horizontal progress bar (`1. Paste Posting` → `2. Confirm Company` → `3. Scam Verdict`) showing the user's current phase. Clicking Step 1 re-opens the posting editor.
3. **Collapsible Input Card (`PostingInput.tsx`):** Clean textarea with channel hint badges (`Job Listing`, `Email`, `WhatsApp / Telegram`, `Offer Letter`), collapsible `"Know their official website or social pages? (optional)"` drawer (`Official Website`, `LinkedIn`, `Instagram`, `X / Twitter`), and `"Analyze Posting"` primary button. Automatically collapses into a compact `"Analyzed Posting · Edit Posting · New Check"` bar once discovery/analysis starts so results stay above the fold.
4. **Cold-Start Resilience Banner:** If `/api/health` takes > 1.5s on initial load, shows `"Waking up server (~30s on free tier)..."` with an instant `"Load a cached demo"` button.
5. **Interactive Company Confirmation Card (Phase A → Phase B Gate):** Appears when web discovery surfaces candidate profiles for the extracted company. Groups candidates into **Official Website**, **LinkedIn**, **Instagram**, and **X / Twitter** with web-discovered items unchecked by default, user-provided items pre-checked, inline custom addition, `"Confirm Selected & Continue Verification"`, and `"None of these match — Skip & Continue"`.
6. **Live Verification Progress (`PipelineStepper.tsx`):** Displays friendly human-readable checks (`Extract Claims`, `Check Red Flags`, `Verify Company`, `Score & Ground`) and truncated mobile-safe tool badges (`Domain Age Check`, `Official Site Lookup`, `Scam Reports Check`, `Social Profiles Check`, `Live Job Board Check`) while scanning, then moves inside the `Details & Trace` tab once finished.
7. **Action-First Verdict Hero (`VerdictSection.tsx`):**
   - Risk badge (`LOW RISK` / `MEDIUM RISK` / `HIGH RISK`) + `"Copy report"` button.
   - Animated semicircular gauge (`0–100`, exact `30/60` ticks) paired with a plain-English **Recommended action** callout and summary explanation.
   - **4-Signal Quick-Check Strip:** `Domain Trust`, `Scam Signals`, `Contact Channel`, and `Hiring Activity` — clicking any card jumps directly to the matching detail tab.
8. **4-Tab Result Workspace (`ResultTabs.tsx`):** Replaces long vertical scrolling with 4 icon-labeled animated tabs (`2×2` grid on mobile, 4 columns on desktop):
   - **Why This Verdict:** Grounded evidence bullets + verbatim red-flag phrases (`EvidenceCard.tsx`).
   - **Company & Role:** LinkedIn-style verified badge, WHOIS age, live `Actively Hiring · N open roles`, official role match, Role Overview strip, and salary benchmarks (`RoleCompanySnapshot.tsx`).
   - **Score Breakdown:** Animated visual rule-by-rule point bars (`100% Code-Scored`) explaining every deterministic deduction/penalty.
   - **Details & Trace:** `ExtractedClaims.tsx`, compact `PipelineStepper.tsx`, and `AgentWorkbench.tsx` (confirmed profiles, WHOIS, similarity, keyword scan, complaints, cleaned summary, Raw JSON toggle).
9. **Partial Deterministic Mode Banner:** Calm amber notice shown when `analysis_mode === "partial_deterministic"`.
10. **Hidden Footer Demo Drawer:** Low-profile `"Developer sample snapshots"` toggle in the footer, collapsed by default, revealing the 6 cached demo buttons only when clicked (also linked from cold-start and error fallback actions).

## 4. Motion Spec
- Card entrance: `fadeSlideUp` `260ms cubic-bezier(0.22, 1, 0.36, 1)`.
- Tab panel transition: `tabPanelEnter` `200ms cubic-bezier(0.22, 1, 0.36, 1)`.
- Gauge arc & score breakdown bars: `barGrow` (`420ms`) and stroke sweep (`700ms cubic-bezier(0.22, 1, 0.36, 1)`).
- Active pipeline node: gentle `2s` opacity/ring pulse (no frantic spinners).
- MUST honor `@media (prefers-reduced-motion: reduce)`.
