> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Codebase Map — JobShield

## Repository Structure
- `agent/` — Core verification pipeline
  - `agent/client.py` — Multi-provider LLM client (`openrouter`, `nvidia`, `fireworks`, `custom`), `get_model_name()`, `is_llm_configured()`, `parse_json_object()`, and `get_fireworks_client()` alias
  - `agent/schema.py` — Pydantic models (`RiskFlags`, `ExtractedPosting`, `UserContext` with optional social/confirmed profiles, `ToolFinding`, `RiskVerdict`)
  - `agent/extraction.py` — LLM claim + `RiskFlags` extraction
  - `agent/fallback_extractor.py` — Pure-Python heuristic claim extraction (`extract_posting_deterministic`) when LLM inference is unavailable
  - `agent/orchestrator.py` — Tool-calling verification loop (`tool_callback`, `TypeError` guard) + confirmed-only `domain_similarity` isolation
  - `agent/synthesis.py` — Deterministic scoring (`explain_base_score`, `compute_base_score`, `derive_risk_label`) + LLM evidence/explanation writer
  - `agent/pipeline.py` — End-to-end `analyze_posting()` and `analyze_posting_deterministic_fallback()`
- `backend/` — FastAPI web server & SPA static host
  - `backend/__init__.py` — Package marker
  - `backend/main.py` — `/api/health`, `/api/demos`, `/api/discover`, `/api/analyze`, `/api/analyze/stream` (SSE + partial deterministic fallback), static `frontend/dist` SPA serving
- `frontend/` — React + Vite + Tailwind v4 + TypeScript "Calm Telemetry" UI
  - `frontend/index.html`, `frontend/package.json`, `frontend/tsconfig.json`, `frontend/vite.config.ts`
  - `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/index.css`, `frontend/src/types.ts`, `frontend/src/api.ts`
  - `frontend/src/components/Header.tsx` — Title, `"How it works"`, Light/Dark toggle (demos hidden from header)
  - `frontend/src/components/JourneySteps.tsx` — Guided 3-step workflow bar (`Paste Posting` → `Confirm Company` → `Scam Verdict`)
  - `frontend/src/components/PostingInput.tsx` — Channel hint badges, collapsible compact summary bar (`Edit Posting` / `New Check`), and voluntary Website/Socials inputs
  - `frontend/src/components/CompanyConfirmation.tsx` — Interactive Phase A → B checkbox gate for confirming discovered company website and social pages
  - `frontend/src/components/PipelineStepper.tsx` — Friendly human-readable pipeline stepper & mobile-safe tool execution badges
  - `frontend/src/components/VerdictSection.tsx` — Action-first Verdict Hero (`Recommended action`, animated SVG gauge with `30/60` ticks, 4-Signal Quick Strip, copyable Markdown report)
  - `frontend/src/components/ResultTabs.tsx` — 4-tab animated workspace (`Why This Verdict`, `Company & Role`, `Score Breakdown`, `Details & Trace`) with visual deterministic rule bars
  - `frontend/src/components/RoleCompanySnapshot.tsx` — LinkedIn-style Verified Company badge, live Actively Hiring open-roles count, official role match, Role Overview strip, and public salary benchmarks
  - `frontend/src/components/ExtractedClaims.tsx` — Extracted claims grid & `RiskFlags` badges
  - `frontend/src/components/EvidenceCard.tsx` — Grounded evidence list & verbatim flagged phrase chips
  - `frontend/src/components/AgentWorkbench.tsx` — Structured cards for User-Confirmed Profiles, WHOIS, domain similarity, red-flag scan, web reviews, LinkedIn presence, cleaned Agent Summary, and Raw JSON toggle
- `tools/` — Verification & scanning tools
  - `tools/redflag_tool.py`, `tools/whois_tool.py`, `tools/search_tool.py` (fixed-backend DDGS search, canonical ranking, 1h discovery TTL cache), `tools/similarity_tool.py`, `tools/hiring_tool.py`
- `tests/` — Offline mock tests, API tests, live smoke tests, and evaluation datasets
  - `tests/test_backend_api.py`, `tests/test_extraction_mock.py`, `tests/test_orchestrator_mock.py`, `tests/test_synthesis_mock.py`, `tests/test_offline.py`, `tests/test_live.py`, `tests/test_pipeline_live.py`
  - `tests/sample_postings.py`, `tests/eval_sample_benchmark.csv`, `tests/eval_modern_validation.csv`, `tests/eval_real_world.csv`
- `script/` — Utility scripts (`generate_demo_cache.py`, `run_eval.py`)
- `docs/` — Canonical documentation (`PRD.md`, `TRD.md`, `DESIGN.md`, `ARCHITECTURE.md`, `FLOWS.md`, `UI-SPEC.md`, `CODEBASE_MAP.md`, `DECISIONS.md`, `TASKS.md`, `TESTS-INSTRUCTIONS.md`)
- Root & repository metadata files: `.devcontainer/`, `.github/workflows/keep_awake.yml`, `LICENSE`, `render.yaml`, `app.py` (legacy Streamlit UI), `demo_cache.json`, `eval_results.json`, `eval_results_real_world.json`, `Dockerfile`, `.dockerignore`, `.gitignore`, `.env.example`, `docker-compose.yml`, `pyproject.toml`, `pyrefly.toml`, `pyrightconfig.json`, `config.yaml`, `requirements.txt`, `README.md`, `PITCH.md`, `DEMO_VIDEO_SCRIPT.md`
