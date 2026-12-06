"""
Module: backend.main
Purpose: FastAPI application exposing JobShield Phase A discovery (/api/discover),
Phase B streaming verification (/api/analyze/stream), synchronous /api/analyze,
/api/health, cached /api/demos, and serving the built React SPA.
Inputs: HTTP JSON requests containing job posting text, optional user-supplied
official website/social URLs, and confirmed profile selections.
Outputs: Discovery candidate lists, JSON analysis payloads, SSE live progress/tool
events, deterministic partial fallbacks on LLM failure, and static SPA assets.
Architecture fit: Web & streaming layer over agent.pipeline, tools.search_tool,
and demo_cache.json; all risk scoring remains deterministic in agent.synthesis.
"""

import asyncio
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent.client import get_active_provider_summary, is_llm_configured
from agent.extraction import extract_posting
from agent.fallback_extractor import extract_posting_deterministic
from agent.pipeline import analyze_posting, analyze_posting_deterministic_fallback
from agent.schema import ExtractedPosting, UserContext
from agent.synthesis import explain_base_score
from tools.redflag_tool import scan_red_flags
from tools.search_tool import discover_company_footprint

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DEMO_CACHE_PATH = BASE_DIR / "demo_cache.json"
FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"

DEMO_DISPLAY_LABELS: Dict[str, str] = {
    "obvious_scam_1": "Obvious scam · Amazon",
    "obvious_scam_2": "Obvious scam · GlobalTech",
    "subtle_scam_1": "Subtle scam · FlexTest",
    "subtle_scam_2": "Subtle scam · AMD",
    "real_posting_1": "Medium risk · Medinex",
    "real_posting_2": "Legit · Stripe",
}


class DiscoverRequest(BaseModel):
    """Phase A request payload for claim extraction and company footprint discovery."""

    posting_text: str = Field(..., min_length=1, description="Raw pasted job posting or recruiter message")
    known_domain: str = Field("", description="Optional official company domain supplied by user")
    known_linkedin: str = Field("", description="Optional official LinkedIn URL supplied by user")
    known_instagram: str = Field("", description="Optional official Instagram URL/handle supplied by user")
    known_twitter: str = Field("", description="Optional official X/Twitter URL/handle supplied by user")


class AnalyzeRequest(BaseModel):
    """Phase B request payload for verification after optional company confirmation."""

    posting_text: str = Field(..., min_length=1, description="Raw pasted job posting or recruiter message")
    known_domain: str = Field("", description="Optional official company domain supplied by user")
    known_linkedin: str = Field("", description="Optional official LinkedIn URL supplied by user")
    known_instagram: str = Field("", description="Optional official Instagram URL/handle supplied by user")
    known_twitter: str = Field("", description="Optional official X/Twitter URL/handle supplied by user")
    confirmed_domains: List[str] = Field(default_factory=list, description="Domains confirmed by user")
    confirmed_social_profiles: Dict[str, List[str]] = Field(
        default_factory=dict, description="Social profile URLs confirmed by user per platform"
    )
    identity_confirmation_used: bool = Field(
        False, description="True if discovery/confirmation ran before analysis"
    )
    extracted: Optional[Dict[str, Any]] = Field(
        None, description="Optional pre-extracted posting object from Phase A"
    )


def _parse_allowed_origins() -> List[str]:
    raw = os.environ.get("ALLOWED_ORIGINS", "*").strip()
    if not raw or raw == "*":
        return ["*"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def _build_user_context(payload: DiscoverRequest | AnalyzeRequest) -> UserContext:
    kwargs: Dict[str, Any] = {
        "known_domain": payload.known_domain.strip() or None,
        "known_linkedin": payload.known_linkedin.strip() or None,
        "known_instagram": payload.known_instagram.strip() or None,
        "known_twitter": payload.known_twitter.strip() or None,
    }
    if isinstance(payload, AnalyzeRequest):
        kwargs["confirmed_domains"] = [d.strip() for d in payload.confirmed_domains if d.strip()]
        kwargs["confirmed_social_profiles"] = {
            k: [u.strip() for u in v if u.strip()]
            for k, v in (payload.confirmed_social_profiles or {}).items()
            if v
        }
        kwargs["identity_confirmation_used"] = payload.identity_confirmation_used
    return UserContext(**kwargs)


def _enrich_cached_result(result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Attach a deterministic score_breakdown to a cached demo result using
    explain_base_score so cached demos display the same point-by-point ledger
    as live analyses. Does not overwrite the stored verdict score/label.
    """
    enriched = dict(result)
    if "score_breakdown" not in enriched:
        try:
            extracted = ExtractedPosting(**enriched.get("extracted", {}))
            redflag_scan = enriched.get("redflag_scan", {})
            similarity = enriched.get("domain_similarity")
            findings = enriched.get("agent_findings", [])
            whois_result = next(
                (f.get("raw") for f in findings if f.get("tool") == "whois_lookup"), None
            )
            computed_score, breakdown = explain_base_score(
                extracted, redflag_scan, similarity, whois_result
            )
            enriched["score_breakdown"] = breakdown
            enriched["computed_breakdown_score"] = computed_score
        except Exception:
            enriched["score_breakdown"] = []
    enriched.setdefault("analysis_mode", "cached_demo")
    enriched.setdefault("llm_warning", None)
    return enriched


def load_demo_cases() -> List[Dict[str, Any]]:
    """Load and enrich cached demo cases from demo_cache.json."""
    if not DEMO_CACHE_PATH.exists():
        return []
    with DEMO_CACHE_PATH.open("r", encoding="utf-8") as f:
        raw_cache: Dict[str, Any] = json.load(f)

    demos: List[Dict[str, Any]] = []
    for key, case in raw_cache.items():
        result = _enrich_cached_result(case.get("result", {}))
        company = (result.get("extracted") or {}).get("company_name")
        fallback_label = f"{case.get('label', key)} · {company}" if company else case.get("label", key)
        demos.append(
            {
                "id": key,
                "label": DEMO_DISPLAY_LABELS.get(key, fallback_label),
                "category": case.get("label", ""),
                "posting_text": case.get("posting_text", ""),
                "result": result,
            }
        )
    return demos


def _format_sse(event_name: str, data: Dict[str, Any]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data)}\n\n"


def _summarize_tool_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """Build a compact, UI-friendly summary for a streamed tool_done SSE event."""
    tool = event.get("tool", "unknown")
    raw = event.get("raw") or {}
    summary_text = "Completed"
    status = "ok"

    if tool == "whois_lookup":
        if raw.get("domain_not_registered"):
            summary_text = f"{raw.get('domain', 'domain')} not registered"
            status = "warn"
        elif raw.get("newly_registered"):
            summary_text = f"{raw.get('domain', 'domain')} age {raw.get('age_days')}d (new)"
            status = "warn"
        elif raw.get("lookup_failed"):
            summary_text = "WHOIS lookup failed"
            status = "muted"
        else:
            summary_text = f"{raw.get('domain', 'domain')} age {raw.get('age_days')}d"
    elif tool == "search_official_domain":
        domains = raw.get("candidate_domains", [])
        summary_text = f"Found {len(domains)} domain candidate(s)" if not raw.get("search_failed") else "Search failed"
    elif tool == "search_company_reviews":
        results = raw.get("results", [])
        summary_text = f"Found {len(results)} review/complaint hit(s)" if not raw.get("search_failed") else "Search failed"
    elif tool == "search_social_presence":
        if raw.get("search_failed"):
            summary_text = "Presence check failed"
            status = "muted"
        elif raw.get("linkedin_present"):
            summary_text = "LinkedIn page found"
        else:
            summary_text = "No LinkedIn page surfaced"
            status = "warn"
    elif tool == "domain_similarity":
        if raw.get("typosquat_suspected"):
            summary_text = f"Typosquat suspected vs {raw.get('best_match')}"
            status = "warn"
        elif raw.get("exact_match"):
            summary_text = f"Matches {raw.get('best_match')}"
        elif raw.get("no_official_domain_found"):
            summary_text = "No official match found"
            status = "warn"
    elif tool == "company_hiring_snapshot":
        if raw.get("actively_hiring"):
            cnt = raw.get("open_roles_count")
            src = raw.get("hiring_source") or "official"
            summary_text = (
                f"Actively hiring · {cnt} open roles ({src})"
                if cnt is not None
                else f"Actively hiring ({src})"
            )
        else:
            summary_text = "Hiring status unverified"
            status = "muted"

    return {
        "tool": tool,
        "args": event.get("args", {}),
        "elapsed_ms": event.get("elapsed_ms", 0),
        "status": status,
        "summary": summary_text,
    }


def _build_error_hint(exc: Exception) -> str:
    msg = str(exc)
    lower = msg.lower()
    provider = get_active_provider_summary().get("provider", "openrouter")
    if "401" in lower or "api key" in lower or "not set" in lower:
        return (
            f"Check OPENROUTER_API_KEY / NVIDIA_API_KEY / FIREWORKS_API_KEY for provider '{provider}' — "
            "ran deterministic partial checks instead."
        )
    if "404" in lower or "model" in lower:
        return f"Configured LLM model slug unavailable for provider '{provider}' — ran deterministic partial checks instead."
    return "Live LLM inference unavailable — ran deterministic partial checks instead."


app = FastAPI(title="JobShield API", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_allowed_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> Dict[str, Any]:
    """Health check endpoint for Docker/load-balancers and UI status pill."""
    demos = load_demo_cases()
    summary = get_active_provider_summary()
    return {
        "status": "ok",
        "demo_cache_loaded": len(demos) > 0,
        "demo_count": len(demos),
        "llm_configured": is_llm_configured(),
        "llm_provider": summary["provider"],
    }


@app.get("/api/demos")
def get_demos() -> Dict[str, Any]:
    """Return pre-computed cached demo postings enriched with score breakdowns."""
    return {"demos": load_demo_cases()}


@app.post("/api/discover")
def discover(payload: DiscoverRequest) -> Dict[str, Any]:
    """
    Phase A endpoint: extract company claims (falling back to deterministic regex
    extraction if LLM fails) and search the web for official website, LinkedIn,
    Instagram, and X/Twitter candidates for user confirmation.
    """
    text = payload.posting_text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="posting_text must not be empty")

    user_ctx = _build_user_context(payload)
    extraction_mode = "llm"
    llm_warning: Optional[str] = None

    try:
        extracted = extract_posting(text)
    except Exception as exc:
        extracted = extract_posting_deterministic(text)
        extraction_mode = "deterministic_fallback"
        llm_warning = f"{_build_error_hint(exc)} ({str(exc)[:140]})"

    candidates = discover_company_footprint(extracted.company_name, user_ctx)
    has_unconfirmed_web = any(
        not item.get("pre_confirmed", False)
        for key in ("official_sites", "linkedin", "instagram", "twitter")
        for item in candidates.get(key, [])
    )

    return {
        "extracted": extracted.model_dump(),
        "extraction_mode": extraction_mode,
        "llm_warning": llm_warning,
        "company_name": extracted.company_name,
        "candidates": candidates,
        "needs_confirmation": has_unconfirmed_web,
    }


def _parse_pre_extracted(payload: AnalyzeRequest) -> Optional[ExtractedPosting]:
    if not payload.extracted:
        return None
    try:
        return ExtractedPosting(**payload.extracted)
    except Exception:
        return None


@app.post("/api/analyze")
def analyze_sync(payload: AnalyzeRequest) -> Dict[str, Any]:
    """Run Phase B verification synchronously, falling back to partial deterministic mode on LLM failure."""
    text = payload.posting_text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="posting_text must not be empty")

    user_ctx = _build_user_context(payload)
    pre_extracted = _parse_pre_extracted(payload)

    try:
        return analyze_posting(
            text,
            known_domain=payload.known_domain.strip(),
            user_context=user_ctx,
            pre_extracted=pre_extracted,
        )
    except Exception as exc:
        return analyze_posting_deterministic_fallback(
            text,
            user_context=user_ctx,
            extracted=pre_extracted,
            llm_warning=f"{_build_error_hint(exc)} ({str(exc)[:140]})",
        )


@app.post("/api/analyze/stream")
async def analyze_stream(payload: AnalyzeRequest) -> StreamingResponse:
    """
    Stream Phase B pipeline stage and tool events as SSE, falling back cleanly
    to partial deterministic verification if LLM inference fails.
    """
    text = payload.posting_text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="posting_text must not be empty")

    known_domain = payload.known_domain.strip()
    user_ctx = _build_user_context(payload)
    pre_extracted = _parse_pre_extracted(payload)

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[Optional[str]] = asyncio.Queue()

    def _push(event_name: str, data: Dict[str, Any]) -> None:
        loop.call_soon_threadsafe(queue.put_nowait, _format_sse(event_name, data))

    def _on_event(event: Dict[str, Any]) -> None:
        ev_type = event.get("type")
        if ev_type in ("stage_start", "stage_done"):
            _push("stage", event)
        elif ev_type == "tool_done":
            _push("tool", _summarize_tool_event(event))

    def _worker() -> None:
        try:
            result = analyze_posting(
                text,
                known_domain=known_domain,
                event_callback=_on_event,
                user_context=user_ctx,
                pre_extracted=pre_extracted,
            )
            _push("result", result)
        except Exception as llm_exc:
            try:
                fallback_result = analyze_posting_deterministic_fallback(
                    text,
                    user_context=user_ctx,
                    extracted=pre_extracted,
                    llm_warning=f"{_build_error_hint(llm_exc)} ({str(llm_exc)[:140]})",
                    event_callback=_on_event,
                )
                _push("result", fallback_result)
            except Exception as fatal_exc:
                _push(
                    "error",
                    {
                        "message": str(fatal_exc),
                        "hint": _build_error_hint(fatal_exc),
                        "partial_redflag_scan": scan_red_flags(text),
                    },
                )
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)

    async def _event_generator():
        worker_task = asyncio.create_task(asyncio.to_thread(_worker))
        try:
            while True:
                chunk = await queue.get()
                if chunk is None:
                    break
                yield chunk
        finally:
            await worker_task

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        """Serve built React SPA index.html for all non-API routes."""
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        candidate = FRONTEND_DIST_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
