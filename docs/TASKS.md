> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Tasks & Handoff — JobShield

## Current state / Next step
- **Current state:** Updated `tools/search_tool.py` to eliminate discovery variance across repeat runs: fixed DDGS backend ordering (`duckduckgo,brave,startpage,yahoo`) with fixed region `wt-wt`, `max_workers=2` + retry to reduce IP rate-limits, URL canonicalization (`twitter.com` -> `x.com`, non-profile subpath filtering), deterministic brand-match ranking, and a thread-safe 1-hour in-memory TTL cache (`clear_discovery_cache()`). Verified all 4 offline unit test suites including new consistency/ranking tests in `tests/test_backend_api.py`.
- **Next step:** Push to `devy52/JobShield`, wait for Render auto-deploy on `https://jobshield-nbd8.onrender.com/`, and verify two back-to-back `/api/discover` calls return identical results.

## Checklist
- [x] Real-world 60-row eval dataset collected via browser (`tests/eval_real_world.csv`)
- [x] Working Python 3.12 `.venv` created
- [x] Canonical `docs/` baseline + ADR-001 through ADR-006
- [x] Multi-provider inference (`openrouter` / `nvidia` / `fireworks`) + active NVIDIA default `nvidia/nemotron-3-ultra-550b-a55b`
- [x] Multi-platform discovery + confirmation gate + LinkedIn-style RoleCompanySnapshot
- [x] Live full-LLM verification on both Fireworks (`deepseek-v4p1-flash`) and NVIDIA Build (`nvidia/nemotron-3-ultra-550b-a55b`)
- [x] Explicit `requests` dependency added (`requirements.txt`, `pyproject.toml`)
- [x] Repository synced to `devy52/JobShield` `main` without pushing local `.env`
- [x] `render.yaml` free Docker Blueprint + `*.tsbuildinfo` ignore added
- [x] Cloud Docker build & initial live deployment verified on Render (`https://jobshield-nbd8.onrender.com/`)
- [x] Cold-start wake banner + cached demo fallback + Render `/api/health` keep-warm workflow
- [x] 60-row real-world eval run (`eval_results_real_world.json`) & public `README.md` updated
- [x] Mobile 3-case + cached demo E2E verification on `https://jobshield-nbd8.onrender.com/`
- [x] Guided 3-step UI redesign, Hero, 4-tab workspace & mobile/desktop E2E verification
- [x] Deterministic website/social discovery, canonical ranking & 1h TTL cache
- [x] Living docs synced (`TASKS.md`, `CODEBASE_MAP.md`, `UI-SPEC.md`, `README.md`)
