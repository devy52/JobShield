> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# User & System Flows — JobShield

## 1. Two-Phase Discover → Confirm → Verify Flow

```mermaid
sequenceDiagram
    participant U as User (React SPA)
    participant B as FastAPI Backend
    participant D as Discovery / Extraction
    participant P as analyze_posting() / Fallback
    participant T as WHOIS / DDGS / Fireworks

    U->>B: POST /api/discover {posting_text, known_domain, known_linkedin, known_instagram, known_twitter}
    B->>D: extract_posting (or deterministic fallback) + discover_company_footprint()
    D->>T: Search official site, LinkedIn, Instagram, X/Twitter
    T-->>D: Candidate links
    D-->>B: Candidates (user-supplied pre_confirmed, web unchecked)
    B-->>U: {extracted, candidates, needs_confirmation}
    alt needs_confirmation == true
        U->>U: Show Confirm Company Identity card (checkboxes + custom add)
        U->>B: POST /api/analyze/stream {confirmed_domains, confirmed_social_profiles, identity_confirmation_used: true}
    else no unconfirmed web candidates
        U->>B: POST /api/analyze/stream {confirmed_domains, confirmed_social_profiles, identity_confirmation_used: true}
    end
    B->>P: Run verification (confirmed domains/socials ONLY)
    P-->>B: SSE event: stage / tool / result (or partial_deterministic fallback)
    B-->>U: Render Gauge, Deterministic Score Ledger & Agent Workbench
```

## 2. Hidden Footer Demo Replay Flow

```mermaid
sequenceDiagram
    participant U as User (React SPA)
    participant B as FastAPI (/api/demos)
    participant C as demo_cache.json

    U->>U: Click collapsed "Developer sample snapshots" in footer
    U->>B: GET /api/demos (lazy-loaded or cached)
    B->>C: Read cached results & compute score_breakdown
    B-->>U: 6 labeled demo cases
    U->>U: Click demo preset pill & replay 4-stage stepper
```
