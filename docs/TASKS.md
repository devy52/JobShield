> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Tasks & Handoff — JobShield

## Current state / Next step
- **Current state:** Live Render deployment (`https://jobshield-nbd8.onrender.com/`, deploy `dep-dcap063bc2fs73ep6oe0`, `NVIDIA_API_KEY` / `nvidia/nemotron-3-ultra-550b-a55b`) passed mobile (`390x844`) E2E verification across 3 live cases + 1 cached demo (`0` JS console errors, `0` HTTP `>=400` requests, zero offline-LLM fallbacks): obvious scam (`100/100 HIGH RISK`, 6 evidence items), legit (`0/100 LOW RISK`, `Actively Hiring · 32 open roles`, 5 evidence items), edge case (`47/100 MEDIUM RISK`, 5 evidence items), and cached `"Legit · Stripe"` (`0/100 LOW RISK`, 6 evidence items). Minor CSS polish item noted: long `company_hiring_snapshot` tool pill overflowed the mobile trace card by 5–7px.
- **Next step:** Configure an external 5-minute UptimeRobot HTTP(s) monitor on `https://jobshield-nbd8.onrender.com/api/health` (alongside `.github/workflows/keep_awake.yml`) to eliminate Render free-tier cold starts, and rotate any tokens pasted in chat (`RENDER_API_KEY`, `HF_TOKEN`, `FIREWORKS_API_KEY`) when convenient.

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
- [x] Living docs synced (`TASKS.md`, `CODEBASE_MAP.md`, `README.md`)
