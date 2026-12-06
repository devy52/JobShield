> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Architectural & Design Decisions (`DECISIONS.md`)

---

## ADR-001: Keep Risk Scoring Deterministic in Python Code
- **Date:** 2026-12-06
- **Status:** accepted
- **Context:** Earlier live runs showed the synthesis LLM ignoring a prompted ±10-point score adjustment bound (swinging scores between 49 and 71 on the same posting). The user asked whether to keep deterministic scoring for reliability and interview credibility.
- **Options considered:**
  1. **Keep deterministic code scoring (`compute_base_score` + `explain_base_score`)** — LLM extracts booleans/facts and writes prose; Python computes the integer score and label.
  2. **Hybrid LLM score adjustment** — allow LLM ±10–20 point adjustment.
  3. **Pure LLM scoring** — let the model choose `0–100` freely.
- **Trade-off matrix:**

| Option | Reproducibility | Explainability | Nuance on novel phrasing | Risk of drift |
| :--- | :--- | :--- | :--- | :--- |
| Deterministic code scoring | High | High (exact point ledger) | Medium (via `RiskFlags`) | Low |
| Hybrid LLM adjustment | Low | Medium | High | High (model broke bounds live) |
| Pure LLM scoring | Very Low | Low | High | Very High |

- **Decision & rationale:** Keep Option 1 and add `explain_base_score()` so the UI displays an exact point-by-point ledger (`+40`, `+25`, etc.) while keeping `compute_base_score()` math unchanged.
- **Consequences:** All scores are 100% reproducible given identical extracted facts and tool results; future rule expansions (like free-email mismatch or regex fees) can plug cleanly into `explain_base_score()`.

---

## ADR-002: Replace Primary UI with React + FastAPI in a Single Multi-Stage Docker Image
- **Date:** 2026-12-06
- **Status:** accepted
- **Context:** The user wants a less cluttered, animated, eye-comfortable UI showing live agent execution details and packaged via Docker for free hosting.
- **Options considered:**
  1. **React (Vite + Tailwind) + FastAPI in one multi-stage Docker container** (port `7860` default, `$PORT` override).
  2. **Two-service split (Vercel frontend + Render backend)**.
  3. **Keep Streamlit `app.py` with injected CSS**.
- **Trade-off matrix:**

| Option | UI polish & SSE streaming | Hosting simplicity | Free hosting fit |
| :--- | :--- | :--- | :--- |
| Single Docker (React + FastAPI) | High (custom SSE stepper, cards, themes) | High (1 image, 0 CORS headaches) | Strong (HF Spaces Docker / Render Docker) |
| Split Vercel + Render | High | Medium (CORS + 2 dashboards) | Strong |
| Streamlit + CSS | Low (full-script reruns, limited motion) | High | Medium |

- **Decision & rationale:** Build Option 1 while preserving `app.py` untouched in the repository as legacy code.
- **Consequences:** Requires Node (`node:22-slim`) in Docker Stage 1; single container works identically locally, on Hugging Face Spaces Docker (`7860`), and on Render Docker (`$PORT`).

---

## ADR-003: Adopt "Calm Telemetry / Editorial Trust" Light-First Design System
- **Date:** 2026-12-06
- **Status:** accepted
- **Context:** Dark navy/amber raw-JSON UI in Streamlit caused visual clutter and misaligned `35/65` gauge ticks vs. `30/60` backend thresholds.
- **Options considered:**
  1. **Calm Telemetry (soft light mode `#F8FAFC` default + low-glare slate dark toggle)** with progressive disclosure cards and `30/60` aligned gauge.
  2. **Cybersecurity neon dark-only dashboard**.
- **Trade-off matrix:**

| Option | Eye comfort | Clarity for non-technical users | Agent transparency |
| :--- | :--- | :--- | :--- |
| Calm Telemetry (light default + dark toggle) | High | High | High (stepper + structured cards + raw toggle) |
| Neon dark dashboard | Low (eye strain) | Medium | Medium |

- **Decision & rationale:** Use Option 1 with `200–350ms` ease-out transitions, `prefers-reduced-motion` support, and human-readable verification cards over raw JSON.
- **Consequences:** All risk semantics align directly to `derive_risk_label()` (`< 30` low, `30–60` medium, `> 60` high).

---

## ADR-004: Human-in-the-Loop Company Discovery & Confirmation Gate + Hidden Demo Drawer
- **Date:** 2026-12-06
- **Status:** accepted
- **Context:** Real companies often share names with unrelated entities (e.g., generic company names), and scammers impersonate real brands across websites and social media (LinkedIn, Instagram, X/Twitter). Auto-accepting web search hits introduces false positives/negatives. Additionally, prominent demo buttons in the main input area distract from the live detector.
- **Options considered:**
  1. **2-phase Discover → User Confirm → Verify flow + voluntary user-supplied Website/LinkedIn/Instagram/X inputs + collapsed footer demo drawer** (and deterministic fallback extraction/verification when LLM is offline).
  2. **Automatic unconfirmed multi-platform lookup** feeding all search hits straight into scoring.
  3. **User-supplied URLs only** with zero automated social/official web discovery.
- **Trade-off matrix:**

| Option | Precision on ambiguous names | User control & transparency | Main detector focus |
| :--- | :--- | :--- | :--- |
| 2-phase Discover + Confirm + Optional User Inputs | High (only user-confirmed profiles count) | High (explicit checkbox confirmation) | High (demos tucked in footer) |
| Auto-accept all search hits | Low (name-collision noise) | Low | Medium |
| Manual inputs only | Medium (high user burden) | High | High |

- **Decision & rationale:** Implement Option 1. Web-discovered candidates (`official_sites`, `linkedin`, `instagram`, `twitter`) start unchecked; user-entered profiles start pre-confirmed; and `domain_similarity` strictly excludes unconfirmed candidates when `identity_confirmation_used=True`. Cached demos move behind a collapsed footer drawer.
- **Consequences:** Live checks take one extra fast discovery step (`POST /api/discover`) before running `POST /api/analyze/stream`, preventing unconfirmed web noise from corrupting verification results.

---

## ADR-005: Public ATS & Market Reference Probing for LinkedIn-Style Company & Role Snapshot
- **Date:** 2026-12-06
- **Status:** accepted
- **Context:** Users want LinkedIn-style context alongside the scam verdict — verified company status, "actively hiring" / live open roles count, role details, and salary benchmarks — without fabricating numbers or introducing brittle authenticated scraping.
- **Options considered:**
  1. **Probe public read-only JSON ATS APIs (Greenhouse, Lever, Ashby) + confirmed-domain metadata + DuckDuckGo salary references (`tools/hiring_tool.py`)** alongside extracted role fields.
  2. **Scrape LinkedIn company pages directly via headless browser.**
  3. **Prompt the LLM to estimate employee count, hiring status, and salary ranges from memory.**
- **Trade-off matrix:**

| Option | Real-time accuracy | Anti-bot / reliability risk | Zero-hallucination guarantee |
| :--- | :--- | :--- | :--- |
| Public ATS JSON APIs + Web Salary Search | High (exact live job counts & URLs) | Low (official public read-only JSON endpoints) | High (shows `Unverified` when absent) |
| Headless LinkedIn scraping | Medium | Very High (login walls, CAPTCHAs, ToS blocks) | High |
| LLM-estimated company/salary stats | Low (stale training data) | Low | Very Low (hallucination risk) |

- **Decision & rationale:** Choose Option 1. Only confirmed company domains are probed for ATS boards and website metadata; missing data is explicitly labeled `"Hiring footprint unverified"` rather than guessed.
- **Consequences:** Works reliably for tech/modern enterprises on Greenhouse/Lever/Ashby and falls back to official-domain careers search or honest `"unverified"` status for companies on private/custom portals.

---

## ADR-006: Multi-Provider Inference (OpenRouter Free / NVIDIA Build for Public Hosting, Fireworks for Local Testing)
- **Date:** 2026-12-06
- **Status:** accepted
- **Context:** Hardcoding Fireworks defaults breaks public free deployments when deployers want zero-cost inference via OpenRouter free models or NVIDIA Build (NIM), whereas local testing uses an active Fireworks API key.
- **Options considered:**
  1. **Multi-provider OpenAI-compatible client (`agent/client.py`)** supporting `openrouter` (`openrouter/free` / `nvidia/nemotron-3-ultra-550b-a55b:free`), `nvidia` (`nvidia/nemotron-3-ultra-550b-a55b`, replacing EOL `meta/llama-3.3-70b-instruct`), `fireworks` (`accounts/fireworks/models/deepseek-v4p1-flash`), and `custom`, auto-detected from environment variables with `get_fireworks_client()` preserved as a backwards-compatible alias.
  2. **Keyless anonymous endpoint (`text.pollinations.ai`) or hardcoding a single provider.**
- **Trade-off matrix:**

| Option | Free public hosting fit | Local testing flexibility | Backwards compatibility |
| :--- | :--- | :--- | :--- |
| Multi-provider OpenAI-compatible client | High (OpenRouter free + NVIDIA Build supported out of the box) | High (1 env var switch) | High (`get_fireworks_client()` alias preserved) |
| Keyless Pollinations Classic | Low (1 req / 45s / IP, 16k char cap, breaks multi-step agents) | Low | Medium |

- **Decision & rationale:** Implement Option 1 in `agent/client.py`, plus resilient JSON extraction (`_parse_json_object`) in `agent/extraction.py` and `agent/synthesis.py`. Both OpenRouter free models and NVIDIA Build require a free API key; keyless endpoints like Pollinations Classic enforce 45-second per-IP cooldowns and 16k-char prompt caps unsuitable for multi-turn agent tool loops.
- **Consequences:** Public Docker deployments only need `OPENROUTER_API_KEY` or `NVIDIA_API_KEY` (with zero code changes); local `.env` points to `fireworks` for testing.



