> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Tasks & Handoff — JobShield

## Current state / Next step
- **Current state:** Verified live against `https://huggingface.co/api/repos/create` that Hugging Face Docker Spaces on `cpu-basic` now return `HTTP 402` (*"hosting Gradio and Docker Spaces on free cpu-basic requires a PRO subscription"*). Added `render.yaml` Blueprint for **Render Free Docker Web Service** (`$0`, no credit card required), added `*.tsbuildinfo` to `.gitignore` and `.dockerignore`, and untracked `frontend/tsconfig.tsbuildinfo`.
- **Next step:** Deploy on Render via Blueprint (`https://render.com/deploy?repo=https://github.com/devy52/JobShield`) with `NVIDIA_API_KEY` (or provide a Render API key after connecting GitHub to Render), or test locally with `docker build -t jobshield:latest .`.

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
- [ ] Cloud/local Docker build verification (HF Docker Space returned HTTP 402 PRO required; Render Blueprint ready)
- [x] Living docs synced (`TASKS.md`, `CODEBASE_MAP.md`, `README.md`)
