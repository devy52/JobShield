> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Product Requirements Document (PRD) — JobShield

## 1. Problem Statement
Job seekers encounter fraudulent listings and recruiter messages across job boards, email, WhatsApp, and Telegram. Platform-native moderation only inspects listings inside a single platform and loses visibility once recruiters pivot off-platform. Users need a fast, transparent way to verify pasted job postings against real-world signals (WHOIS domain age, official domain search, typosquat checks, public scam complaints, LinkedIn presence) and understand *why* a posting is flagged.

## 2. Target Users
- **Global & Indian job seekers** evaluating unsolicited recruiter messages (WhatsApp, Telegram, Gmail/Outlook) or unfamiliar postings.
- **Technical reviewers & hackathon/interview evaluators** inspecting deterministic scoring reliability and live agent tool execution.

## 3. Goals & Core Requirements
1. **Deterministic Risk Scoring (Non-Negotiable):** `risk_score` (0–100) and `risk_label` (`low` < 30, `medium` 30–60, `high` > 60) MUST be computed deterministically in Python code (`compute_base_score` / `explain_base_score`), never freely chosen by an LLM.
2. **Transparent "Agent's Work" Workbench:** Users MUST be able to inspect every point added to the risk score (deterministic score ledger), extracted claims, WHOIS registration details, domain similarity comparison, web complaint snippets, LinkedIn check results, and optional raw JSON.
3. **Calm, Eye-Comfortable, Animated UI:**
   - Default soft light theme with low-glare slate dark mode toggle.
   - Real-time animated 4-stage pipeline stepper during live analysis (via SSE) and brisk replay animation for cached demo presets.
   - Progressive disclosure so first-time users are not overwhelmed by raw JSON walls.
4. **Human-in-the-Loop Company Discovery & Voluntary Inputs:**
   - Users MAY optionally supply the company's known official website, LinkedIn, Instagram, or X/Twitter alongside the posting.
   - Before running final verification, JobShield searches the web for the company's official website and social pages (LinkedIn, Instagram, X/Twitter) and asks the user to confirm which profiles actually belong to the company.
   - Only user-confirmed profiles are considered in `domain_similarity` and company profile verification.
5. **Main Detector Focus (Hidden Demos) & Offline-Safe Fallback:**
   - Cached demo examples MUST stay tucked away inside a collapsed developer drawer in the footer so the live detector remains the primary focus.
   - If the LLM inference API is unavailable, the live pipeline MUST degrade honestly to deterministic heuristic extraction + live web discovery + live WHOIS + confirmed-domain similarity + deterministic score ledger (`partial_deterministic`).
6. **LinkedIn-Style Company & Role Snapshot:**
   - Alongside the risk verdict, users MUST see a grounded **Company & Role Snapshot** showing Verified Company status, live `"Actively Hiring"` status & open role counts from public ATS boards (Greenhouse, Lever, Ashby) or confirmed careers pages, whether the pasted role title matches a live official opening, extracted role/location/type/experience metadata, annualized salary equivalents, and public salary benchmark references.
   - Missing or unverified metrics MUST NEVER be fabricated; display `"Hiring footprint unverified"` or `"Not stated"` honestly.
7. **Free Single-Container Docker Hosting:**
   - Packaged as a single multi-stage Docker image serving both the built React SPA and FastAPI backend on `PORT` (default `7860` for Hugging Face Spaces Docker, configurable for Render Docker).

## 4. Non-Goals (Out of Scope for This Iteration)
- Modifying deterministic scoring weights or thresholds in `agent/synthesis.py`.
- Rewriting `tests/eval_real_world.csv` or changing benchmark evaluation metrics.
- Adding persistent user accounts, databases, or OCR/browser-extension inputs.
