> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Tests & Verification Instructions — JobShield

## 1. Python Unit & API Tests (Offline, No Network Needed)
Run inside the project `.venv`:
```powershell
.\.venv\Scripts\python.exe -m tests.test_extraction_mock
.\.venv\Scripts\python.exe -m tests.test_orchestrator_mock
.\.venv\Scripts\python.exe -m tests.test_synthesis_mock
.\.venv\Scripts\python.exe -m tests.test_backend_api
```

## 2. Frontend Build Verification
```powershell
cd frontend
npm install
npm run build
```
Must exit with code `0` and produce `frontend/dist/index.html`.

## 3. Docker Build & Local Run
```powershell
docker build -t jobshield:latest .
docker run -d --name jobshield-test -p 7860:7860 --env-file .env jobshield:latest
```
Check health & demos:
```powershell
Invoke-RestMethod http://127.0.0.1:7860/api/health
Invoke-RestMethod http://127.0.0.1:7860/api/demos
```
Stop & clean up test container:
```powershell
docker rm -f jobshield-test
```

## 4. Live Local Server Fallback (If Docker Daemon Is Stopped)
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 7860
```
Open `http://127.0.0.1:7860` in a browser and verify Light/Dark mode, demo presets, gauge thresholds (`30/60`), deterministic score ledger, and "Inspect the Agent's Work" cards with zero console errors.
