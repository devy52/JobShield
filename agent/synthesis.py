"""
Module: agent.synthesis
Purpose: Compute deterministic risk scores and rule-level score breakdowns from
extracted posting facts and verification tool results, and synthesize grounded
evidence bullets and plain-English explanations via the configured LLM.
Inputs: ExtractedPosting, red-flag scan dict, and agent verification result dict.
Outputs: RiskVerdict and structured score breakdown items.
Architecture fit: Final stage of agent.pipeline; keeps numeric scoring 100%
code-controlled (ADR-001) while allowing the LLM to write narrative text only.
"""

import json
import os
from typing import Dict, List, Optional, Tuple

from agent.client import get_fireworks_client, get_model_name, parse_json_object
from agent.schema import ExtractedPosting, RiskVerdict


from dotenv import load_dotenv
load_dotenv()

SYNTHESIS_MODEL = get_model_name("synthesis")

LOW_MAX_SCORE = 29
MEDIUM_MAX_SCORE = 60

WHOIS_NOT_REGISTERED_POINTS = 40
WHOIS_NEWLY_REGISTERED_POINTS = 30
TYPOSQUAT_POINTS = 25
NO_OFFICIAL_DOMAIN_POINTS = 20
FAKE_CHECK_POINTS = 30
UPFRONT_PAYMENT_POINTS = 22
NO_INTERVIEW_POINTS = 15
UNREALISTIC_PAY_POINTS = 10
RED_FLAG_PHRASE_STEP = 4
RED_FLAG_PHRASE_CAP = 12
DETERMINISTIC_HIT_STEP = 3
DETERMINISTIC_HIT_CAP = 10
OFF_PLATFORM_NO_DOMAIN_POINTS = 15
OFF_PLATFORM_CHANNELS = ("whatsapp", "telegram", "text")

# risk_score/risk_label are computed entirely in code from compute_base_score,
# not asked of or accepted from the model. A prompted "adjust by at most 10
# points" bound turned out not to be reliably respected in practice -- observed
# live runs on a ~25-40 baseline (no domain claimed, so WHOIS/similarity never
# fire) came back scored as high as 71, meaning the model was freely overriding
# the number despite the instruction. The fix is enforcing this in code, not
# writing a stricter-sounding prompt and hoping. The LLM's job now is narrower
# and more reliable: write evidence + explanation grounded in what the tools
# actually found, nothing else.
SYSTEM_PROMPT = """You are writing the evidence and explanation for a job-posting
scam risk assessment. You'll be given extracted posting facts, a risk score that
has ALREADY been finalized by deterministic rules (you do not compute or change
it), and raw findings from verification tools (WHOIS, live search, reviews search,
social presence, domain similarity).

Return ONLY valid JSON matching this schema, no prose outside the JSON, no markdown
code fences:
{
  "evidence": [string, ...],
  "explanation": string
}

Rules:
- evidence: 3-6 short bullet points, each grounded in a specific fact from the tool
  findings or a verbatim entry from red_flag_phrases. Do not invent evidence that
  isn't backed by what you were given -- if there isn't much evidence, say fewer,
  honest things rather than padding the list. If the evidence is thin, say so
  rather than manufacturing bullets.
- explanation: 2-4 plain-English sentences a non-technical job seeker could
  understand, consistent with the given risk_label. Frame this as a risk signal,
  not a verdict -- e.g. "this posting shows strong signs of being fraudulent,"
  not "this is definitely a scam."
"""


def explain_base_score(
    extracted: ExtractedPosting,
    redflag_result: dict,
    similarity_result: Optional[dict],
    whois_result: Optional[dict],
) -> Tuple[int, List[Dict]]:
    """
    Compute the deterministic risk score and a structured rule-by-rule ledger
    explaining every point added. Both compute_base_score() and the UI score
    ledger derive from this single source of truth so scores and explanations
    can never drift.
    """
    score = 0
    breakdown: List[Dict] = []

    if whois_result:
        domain_label = whois_result.get("domain") or "claimed domain"
        if whois_result.get("domain_not_registered"):
            score += WHOIS_NOT_REGISTERED_POINTS  # claimed domain doesn't exist at all -- stronger than "new"
            breakdown.append(
                {
                    "id": "whois_not_registered",
                    "label": "Unregistered claimed domain",
                    "category": "domain",
                    "points": WHOIS_NOT_REGISTERED_POINTS,
                    "detail": f"WHOIS returned no registration record for {domain_label}.",
                }
            )
        elif whois_result.get("newly_registered"):
            age_days = whois_result.get("age_days")
            score += WHOIS_NEWLY_REGISTERED_POINTS
            breakdown.append(
                {
                    "id": "whois_newly_registered",
                    "label": "Newly registered domain (< 180 days)",
                    "category": "domain",
                    "points": WHOIS_NEWLY_REGISTERED_POINTS,
                    "detail": (
                        f"{domain_label} was registered {age_days} days ago."
                        if age_days is not None
                        else f"{domain_label} was recently registered."
                    ),
                }
            )

    if similarity_result:
        claimed_dom = similarity_result.get("claimed_domain") or "claimed domain"
        best_match = similarity_result.get("best_match")
        if similarity_result.get("typosquat_suspected"):
            score += TYPOSQUAT_POINTS
            breakdown.append(
                {
                    "id": "typosquat_suspected",
                    "label": "Lookalike / typosquat domain",
                    "category": "domain",
                    "points": TYPOSQUAT_POINTS,
                    "detail": f"{claimed_dom} closely resembles {best_match or 'an official domain'}.",
                }
            )
        elif similarity_result.get("no_official_domain_found"):
            score += NO_OFFICIAL_DOMAIN_POINTS
            breakdown.append(
                {
                    "id": "no_official_domain_found",
                    "label": "No matching official domain found",
                    "category": "domain",
                    "points": NO_OFFICIAL_DOMAIN_POINTS,
                    "detail": f"Could not verify {claimed_dom} against live official company search results.",
                }
            )

    flags = extracted.risk_flags
    if flags.has_fake_check_or_reshipping:
        score += FAKE_CHECK_POINTS  # specific, high-confidence scam mechanic
        breakdown.append(
            {
                "id": "flag_fake_check_or_reshipping",
                "label": "Fake check or package reshipping mechanic",
                "category": "pattern",
                "points": FAKE_CHECK_POINTS,
                "detail": "Posting describes sending a check/funds to buy gear or reshipping packages.",
            }
        )
    if flags.has_upfront_payment:
        score += UPFRONT_PAYMENT_POINTS
        breakdown.append(
            {
                "id": "flag_upfront_payment",
                "label": "Upfront fee or payment requested",
                "category": "pattern",
                "points": UPFRONT_PAYMENT_POINTS,
                "detail": "Applicant is asked to pay for registration, training, certification, or equipment.",
            }
        )
    if flags.has_no_interview_pressure:
        score += NO_INTERVIEW_POINTS
        breakdown.append(
            {
                "id": "flag_no_interview_pressure",
                "label": "No-interview / instant-hire pressure",
                "category": "pattern",
                "points": NO_INTERVIEW_POINTS,
                "detail": "Posting promises immediate hire or skips standard screening.",
            }
        )
    if flags.has_unrealistic_pay:
        score += UNREALISTIC_PAY_POINTS
        breakdown.append(
            {
                "id": "flag_unrealistic_pay",
                "label": "Unrealistic compensation for effort",
                "category": "pattern",
                "points": UNREALISTIC_PAY_POINTS,
                "detail": f"Stated compensation ({extracted.salary_range or 'high pay'}) is disproportionate to stated requirements.",
            }
        )

    # Backup signals, deliberately capped low now that risk_flags is primary
    phrase_pts = min(len(extracted.red_flag_phrases) * RED_FLAG_PHRASE_STEP, RED_FLAG_PHRASE_CAP)
    if phrase_pts > 0:
        score += phrase_pts
        breakdown.append(
            {
                "id": "verbatim_red_flag_phrases",
                "label": "Suspicious verbatim phrases quoted",
                "category": "pattern",
                "points": phrase_pts,
                "detail": f"{len(extracted.red_flag_phrases)} suspicious phrase(s) extracted ({RED_FLAG_PHRASE_STEP} pts each, cap {RED_FLAG_PHRASE_CAP}).",
            }
        )

    total_hits = redflag_result.get("total_hits", 0)
    hit_pts = min(total_hits * DETERMINISTIC_HIT_STEP, DETERMINISTIC_HIT_CAP)
    if hit_pts > 0:
        score += hit_pts
        cats = ", ".join(redflag_result.get("categories_triggered", [])) or "known phrases"
        breakdown.append(
            {
                "id": "deterministic_redflag_hits",
                "label": "Deterministic keyword scanner matches",
                "category": "pattern",
                "points": hit_pts,
                "detail": f"{total_hits} exact phrase hit(s) across: {cats} ({DETERMINISTIC_HIT_STEP} pts each, cap {DETERMINISTIC_HIT_CAP}).",
            }
        )

    domain_claimed = extracted.claimed_domain or extracted.claimed_email_domain
    off_platform = any(
        x in (extracted.contact_channel or "").lower() for x in OFF_PLATFORM_CHANNELS
    )
    if not domain_claimed and off_platform:
        score += OFF_PLATFORM_NO_DOMAIN_POINTS
        breakdown.append(
            {
                "id": "off_platform_no_domain",
                "label": "Off-platform contact without corporate domain",
                "category": "channel",
                "points": OFF_PLATFORM_NO_DOMAIN_POINTS,
                "detail": f"Directs candidates to {extracted.contact_channel} with no verifiable company domain.",
            }
        )

    clamped = max(0, min(100, score))
    return clamped, breakdown


def compute_base_score(
    extracted: ExtractedPosting,
    redflag_result: dict,
    similarity_result: Optional[dict],
    whois_result: Optional[dict],
) -> int:
    """
    Deterministic scoring rubric -- this is the ONLY thing that determines
    risk_score. Kept in code, not left to the LLM even partially, after prompted
    bounds on LLM score adjustment proved unreliable in practice.
    """
    score, _ = explain_base_score(extracted, redflag_result, similarity_result, whois_result)
    return score


def derive_risk_label(score: int) -> str:
    """Map deterministic 0-100 risk score into low/medium/high band."""
    if score <= LOW_MAX_SCORE:
        return "low"
    if score <= MEDIUM_MAX_SCORE:
        return "medium"
    return "high"


def synthesize_risk(extracted: ExtractedPosting, redflag_result: dict, agent_result: dict) -> RiskVerdict:
    whois_result = next(
        (f["raw"] for f in agent_result["findings"] if f["tool"] == "whois_lookup"), None
    )
    similarity_result = agent_result.get("domain_similarity")

    base_score = compute_base_score(extracted, redflag_result, similarity_result, whois_result)
    risk_label = derive_risk_label(base_score)

    context = {
        "extracted_posting": extracted.model_dump(),
        "deterministic_red_flags": redflag_result,
        "risk_score": base_score,
        "risk_label": risk_label,
        "tool_findings": agent_result["findings"],
        "domain_similarity": similarity_result,
        "agent_notes": agent_result.get("agent_notes", ""),
    }

    client = get_fireworks_client()
    response = client.chat.completions.create(
        model=get_model_name("synthesis"),
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(context, indent=2)},
        ],
        temperature=0,
    )
    data = parse_json_object(response.choices[0].message.content)

    # risk_score/risk_label are NEVER taken from the model's output, even if it
    # includes them anyway -- always overwritten with the deterministic values.
    return RiskVerdict(
        risk_score=base_score,
        risk_label=risk_label,
        evidence=data.get("evidence", []),
        explanation=data.get("explanation", ""),
    )
