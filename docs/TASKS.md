> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Tasks & Handoff — JobShield

## Current state / Next step
- **Current state:** Added explicit `requests` dependency (`requirements.txt`, `pyproject.toml`), synced local workspace onto `devy52/JobShield` `main` (untracking previously committed `.env`, `pyvenv.cfg`, `etc/`, `share/`, and `__pycache__/` files from `HEAD` while preserving local `.env` outside git), and updated `docs/TASKS.md` and `docs/CODEBASE_MAP.md`. Local `docker build -t jobshield:latest .` was attempted inside the agent shell and failed during `FROM` base-image metadata fetch due to the sandbox HTTPS proxy TLS CA (`x509: certificate signed by unknown authority` on `https://auth.docker.io/token`), so container build verification remains pending on an unproxied local terminal or Hugging Face Spaces' cloud builder.
- **Next step:** Run `docker build -t jobshield:latest .` in an unproxied terminal if verifying locally, or push/configure a Hugging Face Docker Space (`sdk: docker`, `app_port: 7860`) with `NVIDIA_API_KEY` or `OPENROUTER_API_KEY` in Space Secrets.

## Checklist
- [x] Real-world 60-row eval dataset collected via browser (`tests/eval_real_world.csv`)
- [x] Working Python 3.12 `.venv` created
- [x] Canonical `docs/` baseline + ADR-001 through ADR-006
- [x] Multi-provider inference (`openrouter` / `nvidia` / `fireworks`) + active NVIDIA default `nvidia/nemotron-3-ultra-550b-a55b`
- [x] Multi-platform discovery + confirmation gate + LinkedIn-style RoleCompanySnapshot
- [x] Live full-LLM verification on both Fireworks (`deepseek-v4p1-flash`) and NVIDIA Build (`nvidia/nemotron-3-ultra-550b-a55b`)
- [x] Explicit `requests` dependency added (`requirements.txt`, `pyproject.toml`)
- [x] Repository synced to `devy52/JobShield` `main` without pushing local `.env`
- [ ] Local/cloud Docker build verification (`docker build` blocked by sandbox proxy TLS CA)
- [x] Living docs synced (`TASKS.md`, `CODEBASE_MAP.md`)
