> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# System Architecture — JobShield

## Overview
JobShield runs as a single containerized service in production: **FastAPI** serves the compiled **React + Vite + Tailwind** SPA and exposes JSON/SSE endpoints over the existing `agent/` verification pipeline and `tools/` modules.

```mermaid
flowchart LR
    User["Job Seeker Browser"] --> SPA["React + Vite + Tailwind SPA"]
    SPA -->|"Phase A: POST /api/discover"| API["FastAPI Backend (backend/main.py)"]
    SPA -->|"Phase B: POST /api/analyze/stream (Confirmed Profiles)"| API
    SPA -.->|"Hidden Footer Drawer: GET /api/demos"| API
    API --> Cache["demo_cache.json"]
    API --> Discover["discover_company_footprint (tools/search_tool.py)"]
    API --> Pipe["analyze_posting / deterministic fallback (agent/pipeline.py)"]

    subgraph Pipeline["Verification Pipeline"]
        S1["1. Extract Claims (LLM or fallback_extractor)"]
        S2["2. Deterministic Red-Flag Scan (tools/redflag_tool.py)"]
        S3["3. Agent Tool Loop (agent/orchestrator.py)"]
        S4["4. Deterministic Score + Synthesis (agent/synthesis.py)"]
        S1 --> S2 --> S3 --> S4
    end

    Pipe --> S1
    Discover --> Search["DuckDuckGo Search (ddgs)"]
    S3 --> Whois["whois_lookup (WHOIS TCP)"]
    S3 --> Search
    S3 --> Sim["domain_similarity (Confirmed Domains Only)"]
    S3 --> Hiring["company_hiring_snapshot (ATS JSON + Site Meta + Salary)"]
    S1 --> FW["Fireworks Inference API"]
    S3 --> FW
    S4 --> FW
```

## Key Boundaries
- **Deterministic Core:** `tools/redflag_tool.py`, `tools/similarity_tool.py`, and `compute_base_score`/`explain_base_score` in `agent/synthesis.py` execute pure Python rules with zero LLM score control.
- **LLM Boundary:** LLMs handle only structured claim extraction (`agent/extraction.py`), tool selection (`agent/orchestrator.py`), and evidence/explanation prose (`agent/synthesis.py`).
- **Container Boundary:** Multi-stage `Dockerfile` builds static frontend assets in Stage 1 (`node:22-slim`) and runs `uvicorn` as non-root `appuser` in Stage 2 (`python:3.12-slim`).
