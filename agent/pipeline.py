"""
Module: agent.pipeline
Purpose: End-to-end job posting verification pipeline combining claim extraction,
deterministic red-flag scanning, agent tool execution, deterministic risk scoring,
and an honest partial deterministic fallback when LLM inference is unavailable.
Inputs: Raw job posting text, optional UserContext / pre-extracted facts, and callbacks.
Outputs: Complete analysis dictionary containing extracted facts, tool findings,
domain similarity, score breakdown ledger, confirmed profiles, and final RiskVerdict.
Architecture fit: Single entry point consumed by FastAPI (backend.main), Streamlit (app.py),
and evaluation scripts.
"""

import inspect
import time
from typing import Callable, Dict, List, Optional

from agent.extraction import extract_posting
from agent.fallback_extractor import extract_posting_deterministic
from agent.orchestrator import run_agent_loop
from agent.schema import ExtractedPosting, RiskVerdict, UserContext
from agent.synthesis import derive_risk_label, explain_base_score, synthesize_risk
from tools.hiring_tool import fetch_company_hiring_snapshot
from tools.redflag_tool import scan_red_flags
from tools.similarity_tool import domain_similarity, merge_domain_candidates
from tools.whois_tool import whois_lookup


def _build_confirmed_profiles(user_context: UserContext) -> Dict[str, object]:
    official_domains = merge_domain_candidates(
        user_context.known_domain or "", user_context.confirmed_domains
    )
    return {
        "official_domains": official_domains,
        "social_profiles": user_context.confirmed_social_profiles or {},
        "confirmation_used": user_context.identity_confirmation_used,
    }


def analyze_posting(
    raw_text: str,
    known_domain: str = "",
    progress_callback: Optional[Callable[[str], None]] = None,
    event_callback: Optional[Callable[[dict], None]] = None,
    user_context: Optional[UserContext] = None,
    pre_extracted: Optional[ExtractedPosting] = None,
) -> dict:
    """
    End-to-end pipeline: extract structured facts -> deterministic red-flag scan
    (always runs, no network) -> agent loop decides which verification tools to
    call -> LLM synthesizes everything into a final risk verdict (scoring is
    fully deterministic; the model only writes evidence/explanation text).
    """
    def _notify(msg: str) -> None:
        if progress_callback:
            progress_callback(msg)

    def _emit(event: dict) -> None:
        if event_callback:
            event_callback(event)

    resolved_ctx = user_context or (UserContext(known_domain=known_domain) if known_domain else UserContext())

    _notify("Reading the posting and pulling out the key claims...")
    _emit({"type": "stage_start", "stage": "extract", "label": "Extracting claims & risk flags"})
    t0 = time.perf_counter()
    extracted = pre_extracted if pre_extracted is not None else extract_posting(raw_text)
    extract_ms = int((time.perf_counter() - t0) * 1000)
    _emit(
        {
            "type": "stage_done",
            "stage": "extract",
            "label": "Claims extracted",
            "elapsed_ms": extract_ms,
            "summary": {
                "company_name": extracted.company_name,
                "claimed_domain": extracted.claimed_email_domain or extracted.claimed_domain,
                "contact_channel": extracted.contact_channel,
            },
        }
    )

    _emit({"type": "stage_start", "stage": "redflag_scan", "label": "Running deterministic pattern scan"})
    t1 = time.perf_counter()
    redflag_result = scan_red_flags(raw_text)
    redflag_ms = int((time.perf_counter() - t1) * 1000)
    _emit(
        {
            "type": "stage_done",
            "stage": "redflag_scan",
            "label": "Pattern scan complete",
            "elapsed_ms": redflag_ms,
            "summary": {
                "total_hits": redflag_result.get("total_hits", 0),
                "categories": redflag_result.get("categories_triggered", []),
            },
        }
    )

    _notify("Checking WHOIS, live search, and reviews for what it can verify...")
    _emit({"type": "stage_start", "stage": "agent_verify", "label": "Running live verification tools"})
    t2 = time.perf_counter()

    def _on_tool(tool_event: dict) -> None:
        _emit(
            {
                "type": "tool_done",
                "stage": "agent_verify",
                "tool": tool_event.get("tool"),
                "args": tool_event.get("args", {}),
                "elapsed_ms": tool_event.get("elapsed_ms", 0),
                "raw": tool_event.get("raw", {}),
            }
        )

    sig = inspect.signature(run_agent_loop)
    if "tool_callback" in sig.parameters:
        agent_result = run_agent_loop(extracted, resolved_ctx, tool_callback=_on_tool)
    else:
        agent_result = run_agent_loop(extracted, resolved_ctx)

    confirmed_profiles = _build_confirmed_profiles(resolved_ctx)
    confirmed_doms: List[str] = list(confirmed_profiles.get("official_domains", []))  # type: ignore[arg-type]
    if not resolved_ctx.identity_confirmation_used:
        # When confirmation wasn't explicitly run (e.g. CLI/tests), fall back to verified search exact match
        sim = agent_result.get("domain_similarity") or {}
        if sim.get("exact_match") and sim.get("best_match") and sim["best_match"] not in confirmed_doms:
            confirmed_doms.append(str(sim["best_match"]))

    ht0 = time.perf_counter()
    company_snapshot = fetch_company_hiring_snapshot(
        extracted.company_name,
        confirmed_doms,
        job_title=extracted.job_title,
        location=extracted.location,
        salary_range=extracted.salary_range,
    )
    _emit(
        {
            "type": "tool_done",
            "stage": "agent_verify",
            "tool": "company_hiring_snapshot",
            "args": {"company": extracted.company_name, "domains": len(confirmed_doms)},
            "elapsed_ms": int((time.perf_counter() - ht0) * 1000),
            "raw": company_snapshot,
        }
    )

    verify_ms = int((time.perf_counter() - t2) * 1000)
    _emit(
        {
            "type": "stage_done",
            "stage": "agent_verify",
            "label": "Verification tools complete",
            "elapsed_ms": verify_ms,
            "summary": {
                "tools_run": [f["tool"] for f in agent_result.get("findings", [])],
            },
        }
    )

    _notify("Weighing the evidence and writing the explanation...")
    _emit({"type": "stage_start", "stage": "synthesize", "label": "Scoring & grounding explanation"})
    t3 = time.perf_counter()
    verdict: RiskVerdict = synthesize_risk(extracted, redflag_result, agent_result)
    whois_result = next(
        (f["raw"] for f in agent_result.get("findings", []) if f["tool"] == "whois_lookup"), None
    )
    _, score_breakdown = explain_base_score(
        extracted, redflag_result, agent_result.get("domain_similarity"), whois_result
    )
    synth_ms = int((time.perf_counter() - t3) * 1000)
    _emit(
        {
            "type": "stage_done",
            "stage": "synthesize",
            "label": "Score & explanation ready",
            "elapsed_ms": synth_ms,
            "summary": {
                "risk_score": verdict.risk_score,
                "risk_label": verdict.risk_label,
            },
        }
    )

    return {
        "extracted": extracted.model_dump(),
        "redflag_scan": redflag_result,
        "agent_findings": agent_result["findings"],
        "domain_similarity": agent_result["domain_similarity"],
        "agent_notes": agent_result["agent_notes"],
        "verdict": verdict.model_dump(),
        "score_breakdown": score_breakdown,
        "analysis_mode": "full_llm",
        "llm_warning": None,
        "confirmed_profiles": confirmed_profiles,
        "company_snapshot": company_snapshot,
    }


def analyze_posting_deterministic_fallback(
    raw_text: str,
    user_context: Optional[UserContext] = None,
    extracted: Optional[ExtractedPosting] = None,
    llm_warning: str = "",
    event_callback: Optional[Callable[[dict], None]] = None,
) -> dict:
    """
    Partial deterministic pipeline executed when LLM inference fails or is
    unconfigured. Runs heuristic extraction (if needed), deterministic red-flag
    scanning, live WHOIS on any claimed domain, confirmed-only domain similarity,
    and deterministic score calculation.
    """
    def _emit(event: dict) -> None:
        if event_callback:
            event_callback(event)

    resolved_ctx = user_context or UserContext()

    _emit({"type": "stage_start", "stage": "extract", "label": "Extracting claims (deterministic fallback)"})
    t0 = time.perf_counter()
    resolved_extracted = extracted if extracted is not None else extract_posting_deterministic(raw_text)
    _emit(
        {
            "type": "stage_done",
            "stage": "extract",
            "label": "Claims extracted (fallback)",
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
        }
    )

    _emit({"type": "stage_start", "stage": "redflag_scan", "label": "Running deterministic pattern scan"})
    t1 = time.perf_counter()
    redflag_result = scan_red_flags(raw_text)
    _emit(
        {
            "type": "stage_done",
            "stage": "redflag_scan",
            "label": "Pattern scan complete",
            "elapsed_ms": int((time.perf_counter() - t1) * 1000),
        }
    )

    _emit({"type": "stage_start", "stage": "agent_verify", "label": "Running deterministic WHOIS & domain checks"})
    t2 = time.perf_counter()
    findings: List[dict] = []
    confirmed_profiles = _build_confirmed_profiles(resolved_ctx)
    if resolved_ctx.identity_confirmation_used:
        findings.append(
            {
                "tool": "confirmed_company_profiles",
                "summary": json_summary_str(confirmed_profiles),
                "raw": confirmed_profiles,
            }
        )

    domain_to_check = resolved_extracted.claimed_email_domain or resolved_extracted.claimed_domain
    whois_result = None
    if domain_to_check:
        wt0 = time.perf_counter()
        whois_result = whois_lookup(domain_to_check)
        w_ms = int((time.perf_counter() - wt0) * 1000)
        findings.append(
            {
                "tool": "whois_lookup",
                "summary": f'{{"domain": "{domain_to_check}"}}',
                "raw": whois_result,
            }
        )
        _emit(
            {
                "type": "tool_done",
                "stage": "agent_verify",
                "tool": "whois_lookup",
                "args": {"domain": domain_to_check},
                "elapsed_ms": w_ms,
                "raw": whois_result,
            }
        )

    similarity_result = None
    if domain_to_check:
        st0 = time.perf_counter()
        candidates = merge_domain_candidates(
            resolved_ctx.known_domain or "", resolved_ctx.confirmed_domains
        )
        similarity_result = domain_similarity(domain_to_check, candidates)
        s_ms = int((time.perf_counter() - st0) * 1000)
        _emit(
            {
                "type": "tool_done",
                "stage": "agent_verify",
                "tool": "domain_similarity",
                "args": {"claimed": domain_to_check, "candidates_count": len(candidates)},
                "elapsed_ms": s_ms,
                "raw": similarity_result,
            }
        )

    confirmed_doms: List[str] = list(confirmed_profiles.get("official_domains", []))  # type: ignore[arg-type]
    ht0 = time.perf_counter()
    company_snapshot = fetch_company_hiring_snapshot(
        resolved_extracted.company_name,
        confirmed_doms,
        job_title=resolved_extracted.job_title,
        location=resolved_extracted.location,
        salary_range=resolved_extracted.salary_range,
    )
    _emit(
        {
            "type": "tool_done",
            "stage": "agent_verify",
            "tool": "company_hiring_snapshot",
            "args": {"company": resolved_extracted.company_name, "domains": len(confirmed_doms)},
            "elapsed_ms": int((time.perf_counter() - ht0) * 1000),
            "raw": company_snapshot,
        }
    )

    _emit(
        {
            "type": "stage_done",
            "stage": "agent_verify",
            "label": "Deterministic checks complete",
            "elapsed_ms": int((time.perf_counter() - t2) * 1000),
        }
    )

    _emit({"type": "stage_start", "stage": "synthesize", "label": "Computing deterministic score"})
    t3 = time.perf_counter()
    score, breakdown = explain_base_score(resolved_extracted, redflag_result, similarity_result, whois_result)
    label = derive_risk_label(score)

    evidence = [f"{item['label']} (+{item['points']} pts): {item['detail']}" for item in breakdown]
    if not evidence:
        evidence = [
            "No deterministic red-flag keywords, unregistered domains, or typosquats fired during partial offline verification."
        ]

    explanation = (
        f"Partial deterministic verification scored {score}/100 ({label} risk) using offline pattern rules"
        + (", live WHOIS" if whois_result else "")
        + (", and confirmed-domain similarity" if similarity_result else "")
        + ". Live LLM reasoning is currently unavailable, so semantic risk nuances and web complaint synthesis were not run."
    )
    _emit(
        {
            "type": "stage_done",
            "stage": "synthesize",
            "label": "Deterministic score ready",
            "elapsed_ms": int((time.perf_counter() - t3) * 1000),
        }
    )

    return {
        "extracted": resolved_extracted.model_dump(),
        "redflag_scan": redflag_result,
        "agent_findings": findings,
        "domain_similarity": similarity_result,
        "agent_notes": "Partial deterministic fallback ran because LLM inference was unavailable.",
        "verdict": {
            "risk_score": score,
            "risk_label": label,
            "evidence": evidence,
            "explanation": explanation,
        },
        "score_breakdown": breakdown,
        "analysis_mode": "partial_deterministic",
        "llm_warning": llm_warning or "LLM inference unavailable; deterministic checks completed.",
        "confirmed_profiles": confirmed_profiles,
        "company_snapshot": company_snapshot,
    }


def json_summary_str(obj: Dict[str, object]) -> str:
    import json
    return json.dumps({"domains": len(obj.get("official_domains", []))})  # type: ignore[arg-type]
