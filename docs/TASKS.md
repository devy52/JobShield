> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Tasks & Handoff — JobShield

## Current state / Next step
- **Current state:** Deployed live and verified end-to-end on Render Free Docker Web Service (`https://jobshield-nbd8.onrender.com/`, service `srv-dcao6t2vcj2c73al3on0`, deploy `dep-dcao6t2vcj2c73al3pfg`) powered by `NVIDIA_API_KEY` (`LLM_PROVIDER=nvidia`, `nvidia/nemotron-3-ultra-550b-a55b`). Verified live `/api/health` (`200 OK`, `llm_configured: true`), `/api/demos` (`200 OK`, `6` demos), `POST /api/analyze` (`200 OK`, `analysis_mode: full_llm`, `0/100 low`, `actively_hiring: true`, `open_roles_count: 32`, `role_match_found: true`), and browser UI check (`0` console errors, `0` failed requests, Dark/Light toggle and optional Company Links verified). Consolidated session keys in gitignored/dockerignored `.env` (`FIREWORKS_API_KEY`, `NVIDIA_API_KEY`, `RENDER_API_KEY`, `HF_TOKEN`).
- **Next step:** Rotate any tokens pasted in chat (`RENDER_API_KEY`, `HF_TOKEN`, `FIREWORKS_API_KEY`) when convenient; optionally run the 60-row eval (`tests/eval_real_world.csv`) locally.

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
- [x] Cloud Docker build & live deployment verified on Render (`https://jobshield-nbd8.onrender.com/`)
- [x] Living docs synced (`TASKS.md`, `CODEBASE_MAP.md`, `README.md`)
