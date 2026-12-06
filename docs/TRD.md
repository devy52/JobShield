> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Technical Requirements Document (TRD) — JobShield

## 1. Runtime & Stack
- **Python Runtime:** Python 3.12 (`.venv` locally, `python:3.12-slim` in Docker).
- **Backend Framework:** FastAPI + Uvicorn (`uvicorn[standard]`), Pydantic v2, OpenAI SDK (multi-provider OpenAI-compatible client: OpenRouter free / NVIDIA Build / Fireworks / custom), `python-whois`, `ddgs`, `tldextract`, `python-dotenv`.
- **Frontend Framework:** React 19 + TypeScript + Vite + Tailwind CSS + `lucide-react` (built via `node:22-slim`).
- **Legacy UI:** Streamlit `app.py` retained in repo for backward compatibility; not exposed in the primary Docker container.

## 2. API Contracts (`backend/main.py`)
- `GET /api/health` → `200 OK`
  - Returns `{"status": "ok", "demo_cache_loaded": bool, "demo_count": int, "llm_configured": bool, "llm_provider": str}`.
- `GET /api/demos` → `200 OK`
  - Loads `demo_cache.json` (`encoding="utf-8"`), assigns distinct display labels, computes `score_breakdown` via `explain_base_score()`, and returns `{"demos": [...]}` (consumed only when the user expands the footer developer drawer).
- `POST /api/discover` → `200 OK`
  - Body: `{"posting_text": str, "known_domain": str = "", "known_linkedin": str = "", "known_instagram": str = "", "known_twitter": str = ""}`
  - Runs `extract_posting` (with deterministic fallback `extract_posting_deterministic` if LLM fails) + `discover_company_footprint()` for official site, LinkedIn, Instagram, and X/Twitter.
  - Returns `{"extracted": dict, "extraction_mode": "llm"|"deterministic_fallback", "llm_warning": str|null, "company_name": str|null, "candidates": {"official_sites": [...], "linkedin": [...], "instagram": [...], "twitter": [...]}, "needs_confirmation": bool}`.
- `POST /api/analyze` → `200 OK` (or `422` on empty `posting_text`)
  - Body: `{"posting_text": str, "known_domain": str = "", "known_linkedin": str = "", "known_instagram": str = "", "known_twitter": str = "", "confirmed_domains": [str], "confirmed_social_profiles": {"linkedin": [], "instagram": [], "twitter": []}, "identity_confirmation_used": bool = false, "extracted": dict|null}`
  - Returns full `analyze_posting()` dict (or `analyze_posting_deterministic_fallback()` if LLM inference fails).
- `POST /api/analyze/stream` → `text/event-stream` (`Cache-Control: no-cache`, `X-Accel-Buffering: no`)
  - Accepts the same `AnalyzeRequest` body as `/api/analyze`.
  - SSE events:
    - `event: stage` — `{"type": "stage_start"|"stage_done", "stage": str, "label": str, "elapsed_ms": int|null, "summary": dict|null}`
    - `event: tool` — `{"tool": str, "args": dict, "elapsed_ms": int, "summary": dict}`
    - `event: result` — full analysis payload (`extracted`, `redflag_scan`, `agent_findings`, `domain_similarity`, `agent_notes`, `verdict`, `score_breakdown`, `analysis_mode`, `llm_warning`, `confirmed_profiles`, `company_snapshot`)
    - `event: error` — emitted only if both live pipeline and deterministic fallback fail.

## 3. Security & Privacy Requirements
- **XSS Prevention:** All posting text, evidence bullets, snippets, and LLM output MUST be rendered via React text bindings (never `dangerouslySetInnerHTML`), and external links MUST use `rel="noopener noreferrer" target="_blank"` with `http:`/`https:` scheme validation.
- **No Secrets in Image or Logs:** `.env` MUST be excluded via `.dockerignore` and `.gitignore`. Runtime API keys MUST be passed via environment variables (`FIREWORKS_API_KEY`, model overrides, `ALLOWED_ORIGINS`, `PORT`).
- **Non-Root Container:** Stage 2 runs as UID `1000` (`appuser`) for Hugging Face Spaces Docker compatibility.

## 4. Packaging & Hosting Target
- Single multi-stage `Dockerfile`:
  - Stage 1 builds `frontend/dist` with Vite.
  - Stage 2 installs Python requirements, copies `agent/`, `tools/`, `backend/`, `demo_cache.json`, `config.yaml`, and `frontend/dist`.
  - Default `PORT=7860` (`CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-7860}"]`).
  - Python `urllib.request` `HEALTHCHECK` against `/api/health` (no `curl` dependency).
