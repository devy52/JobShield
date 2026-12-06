"""
Module: agent.fallback_extractor
Purpose: Pure-Python heuristic claim extraction used when LLM inference is
unavailable (e.g. missing/expired API key), so Phase A discovery and deterministic
scoring still function without crashing.
Inputs: Raw job posting text.
Outputs: ExtractedPosting populated strictly from literal text patterns.
Architecture fit: Offline fallback for agent.extraction.extract_posting().
"""

import re
from typing import List, Optional

from agent.schema import ExtractedPosting, RiskFlags
from tools.redflag_tool import scan_red_flags

EMAIL_RE = re.compile(r"\b([a-zA-Z0-9._%+-]+@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,}))\b")
URL_RE = re.compile(r"\b(?:https?://)?(?:www\.)?([a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+)(?:/[^\s,)]*)?")
SALARY_RE = re.compile(
    r"(?:(?:US\$|\$|₹|INR|Rs\.?|GBP|£|EUR|€|AUD|CAD|SGD)\s?[\d,]+(?:\.\d+)?(?:\s?[-–to]+\s?(?:US\$|\$|₹|INR|Rs\.?|GBP|£|EUR|€|AUD|CAD|SGD)?\s?[\d,]+(?:\.\d+)?)?(?:\s?(?:/|\bper\b)?\s?(?:hr|hour|day|week|wk|month|mo|year|yr|annum|LPA|P\.M\.))?)",
    re.IGNORECASE,
)

FREE_EMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "yahoo.co.in",
    "outlook.com",
    "outlook.in",
    "hotmail.com",
    "live.com",
    "icloud.com",
    "proton.me",
    "protonmail.com",
    "dr.com",
    "contractor.net",
}

SOCIAL_HOST_SKIP = {
    "wa.me",
    "t.me",
    "teams.live.com",
    "join.skype.com",
    "forms.gle",
    "docs.google.com",
    "bit.ly",
    "tinyurl.com",
}


def _extract_company_name(raw_text: str, email_domain: Optional[str], claimed_domain: Optional[str]) -> Optional[str]:
    lines = [line.strip() for line in (raw_text or "").splitlines() if line.strip()]
    for line in lines[:12]:
        m = re.match(r"^(?:company(?:\s+name)?|organization|employer)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
        if m:
            candidate = m.group(1).strip(" .|,-")
            if 1 <= len(candidate) <= 80:
                return candidate

    about_m = re.search(r"\bAbout\s+([A-Z][A-Za-z0-9&.\- ]{1,45}?)(?:\n|:|\bis\b)", raw_text or "")
    if about_m:
        cand = about_m.group(1).strip()
        if cand.lower() not in {"the role", "us", "the company", "the team", "this role", "the job"}:
            return cand

    at_m = re.search(
        r"(?:on behalf of|recruiter at|welcome to|join|from|position at)\s+([A-Z][A-Za-z0-9&.\- ]{1,40}?)(?:[.,!\n]|$)",
        raw_text or "",
    )
    if at_m:
        return at_m.group(1).strip()

    # HN-style "Company | Role | Location"
    if lines and "|" in lines[0]:
        first_seg = lines[0].split("|", 1)[0].strip()
        if 2 <= len(first_seg) <= 45 and not first_seg.lower().startswith("http"):
            return first_seg

    # Fallback to corporate domain root if non-free
    dom = email_domain or claimed_domain
    if dom and dom.lower() not in FREE_EMAIL_DOMAINS:
        root = dom.split(".")[0]
        if len(root) >= 2:
            return root.capitalize()

    return None


def _detect_contact_channel(raw_text: str) -> Optional[str]:
    lower = (raw_text or "").lower()
    channels: List[str] = []
    if "whatsapp" in lower or "wa.me/" in lower:
        channels.append("WhatsApp")
    if "telegram" in lower or "t.me/" in lower:
        channels.append("Telegram")
    if "signal" in lower:
        channels.append("Signal")
    if "teams.live.com" in lower or "microsoft teams" in lower:
        channels.append("Microsoft Teams")
    if "skype" in lower:
        channels.append("Skype")
    if "text" in lower and ("interview" in lower or "message" in lower):
        channels.append("Text message")
    return ", ".join(channels) if channels else None


def _extract_job_title(raw_text: str) -> Optional[str]:
    lines = [line.strip() for line in (raw_text or "").splitlines() if line.strip()]
    for line in lines[:10]:
        m = re.match(r"^(?:job\s*title|position|role|title)\s*[:\-]\s*(.+)$", line, re.IGNORECASE)
        if m:
            title = m.group(1).strip(" .|-")
            if 2 <= len(title) <= 90:
                return title
    # HN style: "Company | Role | Location"
    if lines and "|" in lines[0]:
        parts = [p.strip() for p in lines[0].split("|")]
        if len(parts) >= 2 and 2 <= len(parts[1]) <= 90:
            return parts[1]
    # Fallback: short first line that isn't a greeting or Company: header
    if lines:
        first = lines[0]
        if (
            3 <= len(first) <= 80
            and not re.match(r"^(?:company|location|salary|dear|hello|hi|greetings)\b", first, re.IGNORECASE)
        ):
            return first
    return None


def _extract_location(raw_text: str) -> Optional[str]:
    for line in (raw_text or "").splitlines()[:15]:
        m = re.match(r"^location\s*[:\-]\s*(.+)$", line.strip(), re.IGNORECASE)
        if m:
            return m.group(1).strip(" .|-")[:80]
    if "remote" in (raw_text or "").lower():
        return "Remote"
    return None


def _extract_employment_type(raw_text: str) -> Optional[str]:
    lower = (raw_text or "").lower()
    if re.search(r"\bfull[- ]?time\b", lower):
        return "Full-time"
    if re.search(r"\bpart[- ]?time\b", lower):
        return "Part-time"
    if re.search(r"\binternship\b|\bintern\b", lower):
        return "Internship"
    if re.search(r"\bcontract(?:or)?\b", lower):
        return "Contract"
    return None


def _extract_experience_level(raw_text: str) -> Optional[str]:
    text = raw_text or ""
    if re.search(r"\bno\s+(?:prior\s+)?experience\s+(?:required|needed)\b", text, re.IGNORECASE):
        return "No experience required"
    yrs = re.search(r"\b(\d+\+?\s*(?:[-–to]+\s*\d+\s*)?years?\s+(?:of\s+)?experience)\b", text, re.IGNORECASE)
    if yrs:
        return yrs.group(1).strip()
    lvl = re.search(r"\b(Entry[- ]level|Junior|Mid[- ]level|Senior|Staff|Principal|Lead)\b", text)
    if lvl:
        return lvl.group(1)
    return None


def extract_posting_deterministic(raw_text: str) -> ExtractedPosting:
    """
    Extract literal email, domain, contact channel, salary, remote flag,
    best-effort company name, and deterministic red-flag hints without an LLM.
    """
    text = raw_text or ""
    lower = text.lower()

    email_match = EMAIL_RE.search(text)
    claimed_email = email_match.group(1) if email_match else None
    claimed_email_domain = email_match.group(2).lower() if email_match else None

    claimed_domain: Optional[str] = None
    for m in URL_RE.finditer(text):
        dom = m.group(1).lower()
        if dom == claimed_email_domain or dom in SOCIAL_HOST_SKIP or dom in FREE_EMAIL_DOMAINS:
            continue
        if any(dom.endswith(tld) for tld in (".com", ".org", ".net", ".io", ".ai", ".dev", ".co", ".in", ".co.in", ".uk", ".ac.uk", ".edu", ".gov", ".jobs", ".tech")):
            claimed_domain = dom
            break

    salary_match = SALARY_RE.search(text)
    salary_range = salary_match.group(0).strip() if salary_match else None

    remote_flag = any(k in lower for k in ("remote", "work from home", "wfh", "telecommut"))
    contact_channel = _detect_contact_channel(text)
    company_name = _extract_company_name(text, claimed_email_domain, claimed_domain)

    scan = scan_red_flags(text)
    verbatim_phrases: List[str] = []
    for hits in scan.get("matches", {}).values():
        for h in hits:
            if h not in verbatim_phrases:
                verbatim_phrases.append(h)

    cats = set(scan.get("categories_triggered", []))
    has_upfront = "upfront_payment" in cats or bool(
        re.search(r"(?:registration|processing|training|security|background\s+check|activation)\s+(?:fee|charge|deposit)\b.{0,40}?(?:\$|rs\.?|inr|₹|£|\d)", lower)
    )
    has_fake_check = "check_reshipping" in cats or bool(
        re.search(r"(?:electronic\s+check|e-check|check)\s+to\s+(?:purchase|buy|set\s+up)|re-?ship|forward\s+packages", lower)
    )
    has_no_interview = "no_interview" in cats or bool(
        re.search(r"\b(?:no\s+interview|immediate\s+hire|hired\s+instantly|fast[- ]track)\b", lower)
    )

    return ExtractedPosting(
        company_name=company_name,
        job_title=_extract_job_title(text),
        location=_extract_location(text),
        employment_type=_extract_employment_type(text),
        experience_level=_extract_experience_level(text),
        claimed_domain=claimed_domain,
        claimed_email=claimed_email,
        claimed_email_domain=claimed_email_domain,
        salary_range=salary_range,
        remote_flag=remote_flag,
        contact_channel=contact_channel,
        red_flag_phrases=verbatim_phrases,
        risk_flags=RiskFlags(
            has_upfront_payment=has_upfront,
            has_fake_check_or_reshipping=has_fake_check,
            has_no_interview_pressure=has_no_interview,
            has_unrealistic_pay=False,
        ),
    )
