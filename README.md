# JobShield

**Evidence-grounded job scam verification with deterministic risk scoring.**

JobShield analyzes pasted job postings, recruiter emails, and off-platform messages (WhatsApp, Telegram, SMS, personal Gmail) to surface fraud signals, verify claimed company domains and public hiring footprints, and compute a **100% deterministic, auditable risk score**.

> **Live App:** https://jobshield-nbd8.onrender.com/ *(Render Free Tier Docker — wakes automatically on first load; the UI displays a waking notice with instant cached demos if cold.)*

![JobShield animated walkthrough — posting input, 100/100 High Risk verdict, grounded evidence, live footprint, Deterministic Score Ledger, and agent trace](docs/assets/jobshield-demo.gif)

![JobShield live verdict showing 100/100 High Risk gauge and pure-Python Deterministic Score Ledger](docs/assets/jobshield-ledger.png)

---

## The Problem

Platform moderation catches suspicious listings hosted directly on major job boards, but modern recruiting scams deliberately pull candidates **off-platform**:

- Moving interviews onto **WhatsApp, Telegram, or Signal** with instant-hire promises
- Spoofing trusted brands (`amazon-hiring-portal-now.xyz`, Gmail/Outlook recruiter addresses, fake offer letters)
- Running **advance-fee** schemes (fake registration/training/onboarding fees, UPI/deposit traps in India, fake equipment checks in the US)
- Harvesting **PII / KYC / bank details** before any verifiable interview

Asking an LLM directly for a `"0–100"` scam score is unreliable across runs—models drift, ignore bounds, or invent unsupported numbers. JobShield separates **structured extraction & evidence gathering (LLM + tools)** from **risk calculation (pure Python rules)** so identical signals always produce the same score.

---

## Architecture

```mermaid
flowchart TD
    U["User Input (Posting text + optional Website / Socials)"] --> D["Phase A: /api/discover (Extraction + Web Footprint Search)"]
    D --> C{"User Confirmation Gate"}
    C -- "Confirm / Add Official Profiles" --> P["Phase B: /api/analyze/stream (SSE Pipeline)"]
    C -- "Skip / None Found" --> P
    P --> E["1. Structured Extraction (agent/extraction.py or fallback_extractor.py)"]
    P --> R["2. Deterministic Pattern Scan (tools/redflag_tool.py)"]
    E --> L["3. Tool-Calling Verification Loop (agent/orchestrator.py)"]
    L --> W["WHOIS Age & Registration (tools/whois_tool.py)"]
    L --> S["Web Search & Reviews (tools/search_tool.py)"]
    L --> M["Confirmed-Only Domain Similarity (tools/similarity_tool.py)"]
    L --> H["Live ATS & Salary Snapshot (tools/hiring_tool.py)"]
    R --> Z["4. Deterministic Score Ledger (agent/synthesis.py: explain_base_score)"]
    W --> Z
    S --> Z
    M --> Z
    H --> G["Grounded Evidence & Explanation Writer (temperature=0)"]
    Z --> G
    G --> UI["React Calm Telemetry UI (Gauge + Ledger + Snapshot + Evidence)"]
```

### Multi-Provider OpenAI-Compatible Backend

`agent/client.py` supports multiple OpenAI-compatible inference providers (auto-detected from environment variables, falling back cleanly to pure-Python `partial_deterministic` mode if inference is offline):

| Provider | Env Var | Default Model | Notes |
| --- | --- | --- | --- |
| **OpenRouter** | `OPENROUTER_API_KEY` | `openrouter/free` | Public free tier (requires free API key) |
| **NVIDIA Build (NIM)** | `NVIDIA_API_KEY` | `nvidia/nemotron-3-ultra-550b-a55b` | Active public tool-calling model used on Render |
| **Fireworks AI** | `FIREWORKS_API_KEY` | `accounts/fireworks/models/deepseek-v4p1-flash` | Local testing & eval runs |

---

## Deterministic Scoring Design

All numerical risk scoring is enforced strictly in Python inside [`agent/synthesis.py`](agent/synthesis.py) (`explain_base_score()`). Even if an LLM returns its own score or label, `synthesize_risk()` overwrites it with `compute_base_score()` and renders the exact point-by-point **Deterministic Score Ledger** in the UI.

| Signal | Points | Category | Condition |
| --- | :---: | --- | --- |
| Unregistered claimed domain | `+40` | Domain | WHOIS returns no registration record (`domain_not_registered`) |
| Newly registered domain | `+30` | Domain | Domain registered `< 180` days ago (`newly_registered`) |
| Fake check / package reshipping | `+30` | Pattern | `risk_flags.has_fake_check_or_reshipping` |
| Lookalike / typosquat domain | `+25` | Domain | Claimed domain closely resembles a confirmed official domain |
| Upfront payment / fee requested | `+22` | Pattern | `risk_flags.has_upfront_payment` |
| No matching official domain found | `+20` | Domain | Live search / confirmed domains fail to match claimed domain |
| No-interview / instant-hire pressure | `+15` | Pattern | `risk_flags.has_no_interview_pressure` |
| Off-platform contact, no domain | `+15` | Channel | WhatsApp / Telegram / SMS channel without corporate domain |
| Unrealistic compensation | `+10` | Pattern | `risk_flags.has_unrealistic_pay` |
| Verbatim suspicious phrases | `+4` each (cap `12`) | Pattern | Exact phrases quoted by extractor (`red_flag_phrases`) |
| Deterministic keyword hits | `+3` each (cap `10`) | Pattern | Regex/phrase hits from `tools/redflag_tool.py` |

- **Clamping & Thresholds:** Total score is clamped to `0–100`.
  - **`0–29` (`low`):** Low Risk
  - **`30–60` (`medium`):** Medium Risk
  - **`61–100` (`high`):** High Risk
- **Identity Confirmation Boundary:** When the Phase A confirmation gate is used, `domain_similarity` checks **only** user-confirmed or user-supplied domains so unrelated web results cannot penalize a legitimate company.

---

## Evaluation Results

Threshold: `risk_label in {"medium", "high"}` (`score >= 30`) counts as flagged. Run via `python -m script.run_eval`.

### 1. Real-World Generalized Benchmark (`tests/eval_real_world.csv`, `n = 60`)

Collected directly from public job boards and documented scam reports across **US, UK, Global, and India** (`30` fraudulent / `30` legitimate), evaluated end-to-end with `LLM_PROVIDER=fireworks` (`accounts/fireworks/models/deepseek-v4p1-flash`, `0` errors across all `60` rows; audit file: [`eval_results_real_world.json`](eval_results_real_world.json)):

| Slice | `n` | TP | FP | TN | FN | Precision | Recall | F1 | Accuracy |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Overall (`eval_real_world.csv`)** | **60** | **23** | **2** | **28** | **7** | **0.920** | **0.767** | **0.836** | **0.850** |
| India | 30 | 12 | 1 | 14 | 3 | 0.923 | 0.800 | 0.857 | 0.867 |
| US | 23 | 11 | 0 | 8 | 4 | 1.000 | 0.733 | 0.846 | 0.826 |
| UK | 3 | 0 | 0 | 3 | 0 | — | — | — | 1.000 |
| Global | 4 | 0 | 1 | 3 | 0 | — | — | — | 0.750 |

- **False positives (`2 / 30` legit):** `REAL_LEGIT_09` (`startup_legit`, `50/medium`) and `IN_LEGIT_09` (`india_startup_legit`, `50/medium`) — both early-stage startups with thin web search footprints / recent WHOIS registration.
- **False negatives (`7 / 30` scams):** 3 short US campus-job scams (`10–27/low`), 1 US lookalike-domain scam (`24/low`), and 3 Indian scams (`india_task_scam` `22/low`, `india_fake_offer_letter` `23/low`, `india_data_entry_or_pii` `23/low`) where scam phrases were subtle and no fake domain could be queried by WHOIS.

### 2. Earlier Synthetic / Sample Benchmark (`tests/eval_sample_benchmark.csv`, `n = 30`)

Stored in [`eval_results.json`](eval_results.json) (`15` fraudulent / `15` legitimate):

- **`TP=13`, `FP=1`, `TN=14`, `FN=2`** — **Precision `0.929`**, **Recall `0.867`**, **F1 `0.897`**, **Accuracy `0.900`**.

---

## Local Development, Docker & Tests

### Python & React Frontend
```bash
# 1. Create and activate Python 3.12 virtual environment
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 2. Configure runtime environment variables (.env is gitignored)
cp .env.example .env

# 3. Build React SPA and launch FastAPI server on port 7860
cd frontend && npm ci && npm run build && cd ..
uvicorn backend.main:app --host 127.0.0.1 --port 7860
```

### Offline & Live Tests
```bash
# Offline deterministic + mocked pipeline/API tests (zero network or API key required)
python -m tests.test_extraction_mock
python -m tests.test_orchestrator_mock
python -m tests.test_synthesis_mock
python -m tests.test_backend_api

# Re-run the 60-row real-world eval (requires configured LLM API key)
python -m script.run_eval --csv tests/eval_real_world.csv --out eval_results_real_world.json --workers 3
```

### Docker & Free Hosting (`render.yaml`)
- **Local container:** `docker build -t jobshield:latest .` then `docker run -p 7860:7860 --env-file .env jobshield:latest` (or `docker compose up --build`).
- **Render Blueprint (Free Tier, `$0`):** Deploy directly via [`render.yaml`](render.yaml) (`https://render.com/deploy?repo=https://github.com/devy52/JobShield`) with `NVIDIA_API_KEY` or `OPENROUTER_API_KEY`.
- **Cold-start mitigation:** Render's free tier spins down after 15 minutes of inactivity. On load, the frontend probes `/api/health`, shows a `"Waking up server (~30s on free tier)..."` notice if booting, keeps cached sample snapshots available in the footer and error fallback, and includes a scheduled [GitHub Actions keep-warm workflow](.github/workflows/keep_awake.yml) alongside optional external 5-minute `/api/health` monitoring (e.g., UptimeRobot).

---

## Repository Layout

See [`docs/CODEBASE_MAP.md`](docs/CODEBASE_MAP.md) and [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for full module documentation. Legacy Streamlit entrypoint remains available at [`app.py`](app.py).
