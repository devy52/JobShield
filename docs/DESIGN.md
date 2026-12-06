> **Docs:** [PRD](PRD.md) · [TRD](TRD.md) · [DESIGN](DESIGN.md) · [ARCHITECTURE](ARCHITECTURE.md) · [FLOWS](FLOWS.md) · [UI-SPEC](UI-SPEC.md) · [CODEBASE_MAP](CODEBASE_MAP.md) · [DECISIONS](DECISIONS.md) · [TASKS](TASKS.md) · [TESTS-INSTRUCTIONS](TESTS-INSTRUCTIONS.md)

# Design Document — JobShield

## 1. Deterministic Score Ledger (`agent/synthesis.py`)
`explain_base_score(extracted, redflag_result, similarity_result, whois_result)` computes the exact same integer score as `compute_base_score(...)` and returns `(score, breakdown)` where each item in `breakdown` describes one triggered rule:
- `id`: stable machine identifier (e.g. `whois_not_registered`, `typosquat_suspected`, `flag_fake_check`)
- `label`: concise human label
- `category`: `"domain"` | `"pattern"` | `"channel"`
- `points`: positive integer weight added
- `detail`: exact evidence string (e.g., domain name, count of matched phrases, contact channel)

`compute_base_score(...)` delegates directly to `explain_base_score(...)[0]` so existing scoring behavior and unit tests remain identical.

## 2. Live Pipeline Observability (`agent/orchestrator.py` & `agent/pipeline.py`)
- `run_agent_loop(..., tool_callback=None)` times each tool execution in milliseconds and emits a structured callback immediately upon completion, including the deterministic `domain_similarity` post-step.
- Invalid LLM tool arguments (`TypeError` on `TOOL_REGISTRY[name](**args)`) are caught and returned to the model as an `{"error": ...}` tool response rather than crashing the loop.
- `analyze_posting(..., event_callback=None)` emits structured `stage_start` and `stage_done` events across the 4 stages (`extract`, `redflag_scan`, `agent_verify`, `synthesize`), forwards tool callbacks, and includes `"score_breakdown"` in the returned dict.

## 3. Multi-Platform Discovery & Confirmation Boundary (`tools/search_tool.py`, `agent/orchestrator.py`)
- `NON_OFFICIAL_DOMAIN_BLOCKLIST` filters out job boards, social platforms, wikis, and review aggregators when discovering official company website candidates.
- `discover_company_footprint(company_name, user_context)` searches DuckDuckGo for `official_sites`, `linkedin`, `instagram`, and `twitter` (`x.com` / `twitter.com`), placing any user-entered items first with `pre_confirmed: True` and web-discovered items with `pre_confirmed: False`.
- When `user_context.identity_confirmation_used` is `True`, `run_agent_loop()` restricts `domain_similarity` candidates strictly to `merge_domain_candidates(user_context.known_domain, user_context.confirmed_domains)` and injects confirmed profiles into the agent prompt and findings (`confirmed_company_profiles`). Unconfirmed web results are excluded.

## 4. Honest Deterministic Fallback (`agent/fallback_extractor.py`, `agent/pipeline.py`)
If LLM inference fails during `/api/discover` or `/api/analyze/stream`, `extract_posting_deterministic()` extracts emails, URLs/domains, contact channels, salary strings, remote indicators, and verbatim red-flag matches using pure Python regexes, and `analyze_posting_deterministic_fallback()` executes live `scan_red_flags()`, live `whois_lookup()`, live confirmed-only `domain_similarity()`, and `explain_base_score()`. Results are explicitly flagged `analysis_mode: "partial_deterministic"` with `llm_warning`.

## 5. LinkedIn-Style Company & Role Snapshot (`tools/hiring_tool.py`)
`fetch_company_hiring_snapshot(company_name, confirmed_domains, job_title, location, salary_range)` runs 4 fast concurrent checks (`HTTP_TIMEOUT_SECONDS = 4`):
1. **Public ATS Probing (`probe_public_ats`):** Queries Greenhouse, Lever, and Ashby public JSON endpoints using slugs derived from confirmed domains to get live `open_roles_count`, up to 5 clickable `sample_roles`, and token-overlap `role_match_found` for `job_title`.
2. **Official Careers Fallback:** When no public ATS matches a confirmed domain, searches `site:<confirmed_domain> careers OR jobs`.
3. **Website Metadata (`probe_website_metadata`):** Fetches `<title>` and `<meta name="description">` over HTTPS (32KB cap) for confirmed domain reachability and company overview peek.
4. **Salary Context (`estimate_annualized_salary`, `search_salary_references`):** Transparently annualizes hourly/daily/monthly pay strings and queries DuckDuckGo for up to 3 public market benchmark links.

## 6. Demo Cache Enrichment (`GET /api/demos`)
`demo_cache.json` stores 6 precomputed analyses from earlier runs. `GET /api/demos` computes `score_breakdown` for each entry using `explain_base_score` over its cached `extracted`, `redflag_scan`, `domain_similarity`, and first `whois_lookup` finding, and pairs each entry with a distinct label (`"Obvious scam · Amazon"`, `"Obvious scam · GlobalTech"`, etc.). In the UI, cached demos stay collapsed inside a subtle footer drawer.
