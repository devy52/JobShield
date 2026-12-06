"""
Module: tests.test_backend_api
Purpose: Offline verification of explain_base_score() parity, multi-platform
company discovery filtering, confirmed-only isolation, deterministic fallback,
and FastAPI endpoints (/api/health, /api/demos, /api/discover, /api/analyze,
/api/analyze/stream).
Usage: python -m tests.test_backend_api
"""

import json
import os
from unittest.mock import patch

from fastapi.testclient import TestClient

import agent.client as client_module
from agent.fallback_extractor import extract_posting_deterministic
import agent.orchestrator as orchestrator_module
import agent.pipeline as pipeline_module
from agent.schema import ExtractedPosting, RiskFlags, UserContext
from agent.synthesis import compute_base_score, explain_base_score
import backend.main as backend_main
import tools.hiring_tool as hiring_tool_module
import tools.search_tool as search_tool_module


def test_explain_base_score_parity() -> None:
    extracted = ExtractedPosting(
        company_name="Amazon",
        claimed_email_domain="arnazon-jobs.com",
        contact_channel="WhatsApp",
        red_flag_phrases=["no interview required", "registration fee of $50"],
        risk_flags=RiskFlags(has_upfront_payment=True, has_no_interview_pressure=True),
    )
    redflags = {"total_hits": 2, "categories_triggered": ["upfront_payment", "no_interview"]}
    similarity = {"typosquat_suspected": True, "best_match": "amazon.jobs", "claimed_domain": "arnazon-jobs.com"}
    whois = {"domain": "arnazon-jobs.com", "domain_not_registered": True}

    score, breakdown = explain_base_score(extracted, redflags, similarity, whois)
    assert score == compute_base_score(extracted, redflags, similarity, whois)
    assert score == 100
    assert sum(item["points"] for item in breakdown) >= 100
    assert any(item["id"] == "whois_not_registered" for item in breakdown)
    print("[PASS] explain_base_score matches compute_base_score and produces itemized ledger")


def test_discover_company_footprint_filters_aggregators() -> None:
    search_tool_module.clear_discovery_cache()
    user_ctx = UserContext(
        known_domain="stripe.com",
        known_instagram="@stripehq",
    )
    fake_site = {
        "candidate_domains": ["stripe.com", "stripe.jobs"],
        "results": [
            {"domain": "stripe.com", "url": "https://stripe.com", "title": "Stripe", "snippet": "Official site"},
            {"domain": "stripe.jobs", "url": "https://stripe.jobs", "title": "Stripe Jobs", "snippet": "Careers"},
        ],
        "search_failed": False,
    }
    fake_social = {
        "linkedin": {"results": [{"url": "https://www.linkedin.com/company/stripe", "title": "Stripe | LinkedIn", "snippet": "Payments"}], "search_failed": False},
        "instagram": {"results": [{"url": "https://www.instagram.com/stripe_other/", "title": "Stripe Other", "snippet": ""}], "search_failed": False},
        "twitter": {"results": [{"url": "https://x.com/stripe", "title": "Stripe (@stripe)", "snippet": ""}], "search_failed": False},
    }

    assert search_tool_module._is_non_official_domain("linkedin.com") is True
    assert search_tool_module._is_non_official_domain("www.indeed.com") is True
    assert search_tool_module._is_non_official_domain("stripe.com") is False

    with patch.object(search_tool_module, "search_official_domain", return_value=fake_site), patch.object(
        search_tool_module, "search_social_profile", side_effect=lambda name, plat, max_results=3: fake_social[plat]
    ):
        footprint = search_tool_module.discover_company_footprint("Stripe", user_ctx)

    assert footprint["official_sites"][0]["domain"] == "stripe.com"
    assert footprint["official_sites"][0]["pre_confirmed"] is True
    assert footprint["official_sites"][1]["domain"] == "stripe.jobs"
    assert footprint["official_sites"][1]["pre_confirmed"] is False
    assert footprint["instagram"][0]["url"] == "https://www.instagram.com/stripehq"
    assert footprint["instagram"][0]["pre_confirmed"] is True
    assert footprint["twitter"][0]["url"] == "https://x.com/stripe"
    assert footprint["twitter"][0]["pre_confirmed"] is False
    print("[PASS] discover_company_footprint merges user pre-confirmed profiles and filters aggregators")


def test_deterministic_extractor_and_confirmed_isolation() -> None:
    sample = (
        "Company: Amazon\n"
        "Remote Data Entry - $45/hr, no interview required.\n"
        "To secure your spot pay registration fee of $50.\n"
        "Contact WhatsApp or careers@arnazon-jobs.com"
    )
    ext = extract_posting_deterministic(sample)
    assert ext.company_name == "Amazon"
    assert ext.claimed_email_domain == "arnazon-jobs.com"
    assert ext.remote_flag is True
    assert ext.risk_flags.has_upfront_payment is True
    assert ext.risk_flags.has_no_interview_pressure is True

    # Confirm isolation: even if search returned unrelated domains, only confirmed_domains count
    with patch.object(pipeline_module, "whois_lookup", return_value={"domain": "arnazon-jobs.com", "domain_not_registered": True}):
        # Case A: user confirmed amazon.jobs -> typosquat_suspected True
        ctx_confirmed = UserContext(
            confirmed_domains=["amazon.jobs"],
            confirmed_social_profiles={"linkedin": ["https://www.linkedin.com/company/amazon"]},
            identity_confirmation_used=True,
        )
        res_confirmed = pipeline_module.analyze_posting_deterministic_fallback(sample, user_context=ctx_confirmed, extracted=ext)
        assert res_confirmed["analysis_mode"] == "partial_deterministic"
        assert res_confirmed["domain_similarity"]["typosquat_suspected"] is True
        assert res_confirmed["confirmed_profiles"]["official_domains"] == ["amazon.jobs"]

        # Case B: user rejected all candidates (confirmed_domains=[]) -> no_official_domain_found True
        ctx_rejected = UserContext(confirmed_domains=[], identity_confirmation_used=True)
        res_rejected = pipeline_module.analyze_posting_deterministic_fallback(sample, user_context=ctx_rejected, extracted=ext)
        assert res_rejected["domain_similarity"]["no_official_domain_found"] is True
        assert res_rejected["domain_similarity"]["typosquat_suspected"] is False
    print("[PASS] deterministic fallback & strict confirmed-domain isolation work as specified")


def test_health_demos_and_discover_endpoint() -> None:
    client = TestClient(backend_main.app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["demo_count"] == 6

    demos = client.get("/api/demos").json()["demos"]
    assert len(demos) == 6
    assert len({d["label"] for d in demos}) == 6

    fake_footprint = {
        "official_sites": [{"domain": "stripe.com", "url": "https://stripe.com", "title": "Stripe", "snippet": "", "source": "web", "pre_confirmed": False}],
        "linkedin": [],
        "instagram": [],
        "twitter": [],
        "search_errors": [],
    }
    with patch.object(backend_main, "extract_posting", side_effect=RuntimeError("401 invalid api key")), patch.object(
        backend_main, "discover_company_footprint", return_value=fake_footprint
    ):
        disc = client.post(
            "/api/discover",
            json={"posting_text": "Company: Stripe\nBackend Engineer at careers.stripe.com"},
        )
    assert disc.status_code == 200
    body = disc.json()
    assert body["extraction_mode"] == "deterministic_fallback"
    assert body["company_name"] == "Stripe"
    assert body["needs_confirmation"] is True
    print("[PASS] /api/health, /api/demos, and /api/discover (with fallback extraction) pass")


def test_analyze_stream_full_and_fallback() -> None:
    client = TestClient(backend_main.app)

    fake_result = {
        "extracted": {"company_name": "Acme", "remote_flag": True, "red_flag_phrases": [], "risk_flags": {}},
        "redflag_scan": {"categories_triggered": [], "matches": {}, "total_hits": 0},
        "agent_findings": [],
        "domain_similarity": None,
        "agent_notes": "Clean check.",
        "verdict": {"risk_score": 0, "risk_label": "low", "evidence": ["No issues found"], "explanation": "Looks normal."},
        "score_breakdown": [],
        "analysis_mode": "full_llm",
        "llm_warning": None,
        "confirmed_profiles": {"official_domains": ["acme.com"], "social_profiles": {}, "confirmation_used": True},
    }

    def fake_analyze(*args, **kwargs):
        ev_cb = kwargs.get("event_callback")
        if ev_cb:
            ev_cb({"type": "stage_start", "stage": "extract", "label": "Extracting"})
            ev_cb({"type": "tool_done", "stage": "agent_verify", "tool": "whois_lookup", "args": {"domain": "acme.com"}, "elapsed_ms": 10, "raw": {"domain": "acme.com", "age_days": 1500}})
            ev_cb({"type": "stage_done", "stage": "synthesize", "label": "Done", "elapsed_ms": 5})
        return fake_result

    with patch.object(backend_main, "analyze_posting", side_effect=fake_analyze):
        with client.stream(
            "POST",
            "/api/analyze/stream",
            json={
                "posting_text": "Software Engineer at Acme",
                "confirmed_domains": ["acme.com"],
                "identity_confirmation_used": True,
            },
        ) as stream_resp:
            assert stream_resp.status_code == 200
            raw_sse = "".join(stream_resp.iter_text())
            assert "event: stage" in raw_sse
            assert "event: tool" in raw_sse
            assert "event: result" in raw_sse

    # Fallback path when analyze_posting raises (e.g. invalid API key)
    with patch.object(backend_main, "analyze_posting", side_effect=RuntimeError("401 invalid key")), patch.object(
        pipeline_module, "whois_lookup", return_value={"domain": "acme.com", "age_days": 1000, "newly_registered": False, "domain_not_registered": False}
    ):
        with client.stream(
            "POST",
            "/api/analyze/stream",
            json={"posting_text": "Immediate start, registration fee required, careers@acme.com"},
        ) as fb_resp:
            assert fb_resp.status_code == 200
            raw_sse = "".join(fb_resp.iter_text())
            assert "event: result" in raw_sse
            assert "partial_deterministic" in raw_sse
    print("[PASS] /api/analyze/stream emits SSE events for both full LLM and partial_deterministic fallback")


def test_hiring_snapshot_and_salary_annualizer() -> None:
    assert "93,600/yr" in (hiring_tool_module.estimate_annualized_salary("$45/hr") or "")
    assert "1.88 LPA" in (hiring_tool_module.estimate_annualized_salary("₹15,700/month") or "")
    assert hiring_tool_module.estimate_annualized_salary("$140,000 - $180,000 / Year") is None

    fake_gh = {
        "provider": "greenhouse",
        "board_slug": "discord",
        "jobs": [
            {"title": "Senior Data Engineer, Ads", "location": "Remote (U.S.)", "url": "https://job-boards.greenhouse.io/discord/jobs/1"},
            {"title": "Product Designer", "location": "San Francisco", "url": "https://job-boards.greenhouse.io/discord/jobs/2"},
        ],
    }
    with patch.object(hiring_tool_module, "_probe_greenhouse", return_value=fake_gh):
        ats = hiring_tool_module.probe_public_ats(["discord"], job_title="Senior Data Engineer, Ads")
    assert ats is not None
    assert ats["provider"] == "greenhouse"
    assert ats["open_roles_count"] == 2
    assert ats["role_match_found"] is True
    assert ats["matched_role"]["title"] == "Senior Data Engineer, Ads"

    with patch.object(hiring_tool_module, "probe_public_ats", return_value=ats), patch.object(
        hiring_tool_module,
        "probe_website_metadata",
        return_value={"reachable": True, "final_url": "https://discord.com", "title": "Discord", "description": "Voice & chat"},
    ), patch.object(
        hiring_tool_module,
        "search_salary_references",
        return_value=[{"title": "Discord Data Engineer Salary", "url": "https://levels.fyi/t/data-engineer", "snippet": "$190k-$250k"}],
    ):
        snap = hiring_tool_module.fetch_company_hiring_snapshot(
            "Discord", ["discord.com"], job_title="Senior Data Engineer, Ads", location="Remote", salary_range="$45/hr"
        )
    assert snap["actively_hiring"] is True
    assert snap["open_roles_count"] == 2
    assert snap["website_meta"]["reachable"] is True
    assert len(snap["salary_references"]) == 1
    assert "93,600/yr" in snap["salary_annualized_note"]
    print("[PASS] hiring_tool probes public ATS boards, matches role titles, and annualizes salary")


def test_multi_provider_client_resolution() -> None:
    # Auto-detect OpenRouter first when OPENROUTER_API_KEY is present
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": "dummy-or-key"}, clear=True):
        assert client_module.detect_provider() == "openrouter"
        cfg = client_module.resolve_llm_config()
        assert cfg["base_url"] == "https://openrouter.ai/api/v1"
        assert client_module.get_model_name("extraction") == "openrouter/free"

    # Auto-detect NVIDIA Build when NVIDIA_API_KEY is present
    with patch.dict(os.environ, {"NVIDIA_API_KEY": "dummy-nv-key"}, clear=True):
        assert client_module.detect_provider() == "nvidia"
        cfg = client_module.resolve_llm_config()
        assert cfg["base_url"] == "https://integrate.api.nvidia.com/v1"
        assert client_module.get_model_name("synthesis") == "nvidia/nemotron-3-ultra-550b-a55b"

    # Explicit Fireworks override + FIREWORKS_*_MODEL slug
    with patch.dict(
        os.environ,
        {
            "LLM_PROVIDER": "fireworks",
            "FIREWORKS_API_KEY": "dummy-fw-key",
            "FIREWORKS_EXTRACTION_MODEL": "accounts/fireworks/models/deepseek-v4p1-flash",
        },
        clear=True,
    ):
        assert client_module.detect_provider() == "fireworks"
        assert client_module.get_model_name("orchestrator") == "accounts/fireworks/models/deepseek-v4p1-flash"

    # Resilient JSON parser handles fences and surrounding prose
    parsed = client_module.parse_json_object('Here is the JSON:\n```json\n{"ok": true}\n```')
    assert parsed == {"ok": True}
    print("[PASS] multi-provider client resolution & JSON parser pass for OpenRouter, NVIDIA, and Fireworks")


def test_discover_company_footprint_consistency_and_ranking() -> None:
    search_tool_module.clear_discovery_cache()

    call_counts = {"site": 0, "social": 0}

    def fake_ddgs(query: str, max_results: int):
        if "official website careers" in query:
            call_counts["site"] += 1
            # Reversed order with unrelated domain first to ensure deterministic brand ranking
            return [
                {"href": "https://otherblog.org/stripe-review", "title": "Blog", "body": ""},
                {"href": "https://www.stripe.jobs/teams", "title": "Stripe Jobs", "body": ""},
                {"href": "https://stripe.com/careers", "title": "Stripe Careers", "body": ""},
            ]
        call_counts["social"] += 1
        if "linkedin" in query:
            return [
                {"href": "https://www.linkedin.com/in/john-doe-stripe", "title": "Person", "body": ""},
                {"href": "https://www.linkedin.com/company/stripe/jobs/", "title": "Stripe Jobs", "body": ""},
                {"href": "https://www.linkedin.com/company/stripe_press?trk=abc", "title": "Stripe Press", "body": ""},
                {"href": "https://www.linkedin.com/company/stripe/", "title": "Stripe", "body": ""},
            ]
        if "instagram" in query:
            return [
                {"href": "https://www.instagram.com/p/XYZ123/", "title": "Post", "body": ""},
                {"href": "https://m.instagram.com/stripehq/?hl=en", "title": "Stripe IG", "body": ""},
            ]
        return [
            {"href": "https://twitter.com/stripe/status/12345", "title": "Tweet", "body": ""},
            {"href": "https://twitter.com/stripe/", "title": "Stripe Twitter", "body": ""},
            {"href": "https://x.com/stripe?lang=en", "title": "Stripe X", "body": ""},
        ]

    with patch.object(search_tool_module, "_ddgs_text", side_effect=fake_ddgs):
        first = search_tool_module.discover_company_footprint("Stripe Inc")
        second = search_tool_module.discover_company_footprint("stripe inc", UserContext(known_domain="custom.stripe.com"))

    # Canonical sorting places exact brand domain/profiles first and strips /status/, /p/, /in/, /jobs/
    assert first["official_sites"][0]["domain"] == "stripe.com"
    assert first["linkedin"][0]["url"] == "https://www.linkedin.com/company/stripe"
    assert all("/in/" not in i["url"] and "/jobs" not in i["url"] for i in first["linkedin"])
    assert [i["url"] for i in first["instagram"]] == ["https://www.instagram.com/stripehq"]
    assert [i["url"] for i in first["twitter"]] == ["https://x.com/stripe"]

    # Second call hit TTL cache (no new DDGS queries fired) while keeping user-provided link isolated
    assert call_counts == {"site": 1, "social": 3}
    assert second["official_sites"][0]["domain"] == "custom.stripe.com"
    assert second["official_sites"][0]["pre_confirmed"] is True
    assert second["official_sites"][1:] == first["official_sites"]
    assert second["linkedin"] == first["linkedin"]
    assert second["instagram"] == first["instagram"]
    assert second["twitter"] == first["twitter"]
    search_tool_module.clear_discovery_cache()
    print("[PASS] discover_company_footprint deterministic ranking, canonicalization, and TTL cache pass")


def run() -> None:
    test_explain_base_score_parity()
    test_discover_company_footprint_filters_aggregators()
    test_deterministic_extractor_and_confirmed_isolation()
    test_health_demos_and_discover_endpoint()
    test_analyze_stream_full_and_fallback()
    test_hiring_snapshot_and_salary_annualizer()
    test_multi_provider_client_resolution()
    test_discover_company_footprint_consistency_and_ranking()
    print("\nAll backend API tests passed.")


if __name__ == "__main__":
    run()
