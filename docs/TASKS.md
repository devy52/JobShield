> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Tasks & Handoff — JobShield

## Current state / Next step
- **Current state:** Completed 60-row real-world evaluation (`tests/eval_real_world.csv` -> `eval_results_real_world.json`, `60/60` evaluated, `0` errors: **Precision `0.920`**, **Recall `0.767`**, **F1 `0.836`**, **Accuracy `0.850`**; India `30/30` F1 `0.857`, US `23/23` F1 `0.846`). Added free-tier cold-start `"Waking up server (~30s on free tier)..."` banner + cached demo fallback (`frontend/src/App.tsx`, `frontend/src/api.ts`), updated `.github/workflows/keep_awake.yml` to ping `https://jobshield-nbd8.onrender.com/api/health`, and rewrote public `README.md` with problem, Mermaid architecture diagram, deterministic scoring table, live URL, and real eval numbers.
- **Next step:** Push to `devy52/JobShield`, wait for Render auto-deploy on `https://jobshield-nbd8.onrender.com/`, and run 3-case live mobile E2E verification (`obvious scam`, `legit posting`, `edge case`).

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
- [ ] Mobile 3-case E2E verification after latest Render deploy
- [x] Living docs synced (`TASKS.md`, `CODEBASE_MAP.md`, `README.md`)
