"""
Module: tools.hiring_tool
Purpose: Gather grounded, LinkedIn-style company & role context: probe public
read-only ATS JSON endpoints (Greenhouse, Lever, Ashby), fetch confirmed website
metadata (title/description), match the pasted role against official openings,
annualize stated pay rates transparently, and gather public salary benchmark links.
Inputs: Company name, confirmed official domains, job title, location, salary range.
Outputs: Structured company_snapshot dict; never fabricates counts or salaries.
Architecture fit: Stage 3 enrichment in agent.pipeline alongside WHOIS and search.
"""

from concurrent.futures import ThreadPoolExecutor
import html as html_lib
import re
from typing import Any, Dict, List, Optional

import requests
from ddgs import DDGS

HTTP_TIMEOUT_SECONDS = 4
MAX_HTML_BYTES = 32768
MAX_SAMPLE_ROLES = 5
MAX_SALARY_REFS = 3
USER_AGENT = "JobShield/0.3 (https://github.com/jobshield)"

TITLE_STOPWORDS = {
    "a", "an", "and", "the", "of", "for", "in", "at", "to", "or", "with", "on", "remote", "hybrid", "onsite"
}


def _derive_ats_slugs(company_name: Optional[str], confirmed_domains: List[str]) -> List[str]:
    slugs: List[str] = []
    for dom in confirmed_domains or []:
        clean = dom.lower().strip()
        if clean.startswith("www."):
            clean = clean[4:]
        root = clean.split(".")[0]
        if root and root not in slugs:
            slugs.append(root)
    if company_name:
        cleaned = re.sub(r"\b(inc|llc|ltd|limited|corp|corporation|pvt|private|technologies|tech|solutions|group)\b", "", company_name.lower())
        compact = re.sub(r"[^a-z0-9]+", "", cleaned)
        dashed = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
        for cand in (compact, dashed):
            if cand and len(cand) >= 2 and cand not in slugs:
                slugs.append(cand)
    return slugs[:4]


def _tokenize_title(title: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", (title or "").lower())
    return {t for t in tokens if len(t) >= 2 and t not in TITLE_STOPWORDS}


def _match_role_in_list(job_title: Optional[str], jobs: List[Dict[str, str]]) -> tuple[Optional[bool], Optional[Dict[str, str]]]:
    if not job_title or not jobs:
        return None, None
    query_tokens = _tokenize_title(job_title)
    if not query_tokens:
        return None, None

    best_score = 0.0
    best_job: Optional[Dict[str, str]] = None
    for job in jobs:
        title_tokens = _tokenize_title(job.get("title", ""))
        if not title_tokens:
            continue
        overlap = len(query_tokens & title_tokens) / len(query_tokens)
        if overlap > best_score:
            best_score = overlap
            best_job = job

    if best_score >= 0.6 and best_job is not None:
        return True, best_job
    return False, None


def _probe_greenhouse(slug: str) -> Optional[Dict[str, Any]]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=HTTP_TIMEOUT_SECONDS)
        if resp.status_code != 200:
            return None
        data = resp.json()
        raw_jobs = data.get("jobs") or []
        if not raw_jobs:
            return None
        jobs = [
            {
                "title": str(j.get("title") or "").strip(),
                "location": str((j.get("location") or {}).get("name") or "").strip(),
                "url": str(j.get("absolute_url") or "").strip(),
            }
            for j in raw_jobs
            if j.get("title")
        ]
        return {"provider": "greenhouse", "board_slug": slug, "jobs": jobs}
    except Exception:
        return None


def _probe_lever(slug: str) -> Optional[Dict[str, Any]]:
    url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=HTTP_TIMEOUT_SECONDS)
        if resp.status_code != 200:
            return None
        raw_jobs = resp.json()
        if not isinstance(raw_jobs, list) or not raw_jobs:
            return None
        jobs = [
            {
                "title": str(j.get("text") or "").strip(),
                "location": str((j.get("categories") or {}).get("location") or "").strip(),
                "url": str(j.get("hostedUrl") or "").strip(),
            }
            for j in raw_jobs
            if j.get("text")
        ]
        return {"provider": "lever", "board_slug": slug, "jobs": jobs}
    except Exception:
        return None


def _probe_ashby(slug: str) -> Optional[Dict[str, Any]]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=HTTP_TIMEOUT_SECONDS)
        if resp.status_code != 200:
            return None
        data = resp.json()
        raw_jobs = data.get("jobs") or []
        if not raw_jobs:
            return None
        jobs = [
            {
                "title": str(j.get("title") or "").strip(),
                "location": str(j.get("location") or "").strip(),
                "url": str(j.get("jobUrl") or "").strip(),
            }
            for j in raw_jobs
            if j.get("title")
        ]
        return {"provider": "ashby", "board_slug": slug, "jobs": jobs}
    except Exception:
        return None


def probe_public_ats(slugs: List[str], job_title: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Query public read-only Greenhouse, Lever, and Ashby job board endpoints
    for candidate company slugs. Returns the first board with active openings.
    """
    for slug in slugs:
        for probe_fn in (_probe_greenhouse, _probe_lever, _probe_ashby):
            hit = probe_fn(slug)
            if hit and hit.get("jobs"):
                jobs = hit["jobs"]
                role_match_found, matched_role = _match_role_in_list(job_title, jobs)
                return {
                    "provider": hit["provider"],
                    "board_slug": hit["board_slug"],
                    "open_roles_count": len(jobs),
                    "sample_roles": jobs[:MAX_SAMPLE_ROLES],
                    "role_match_found": role_match_found,
                    "matched_role": matched_role,
                }
    return None


def probe_website_metadata(domain: str) -> Dict[str, Any]:
    """
    Safely fetch <title> and <meta name="description"> from a confirmed official
    domain over HTTPS, capped at 32KB and 4s timeout.
    """
    clean = (domain or "").strip().lower()
    if not clean:
        return {"reachable": False, "final_url": None, "title": None, "description": None}
    url = f"https://{clean}" if not clean.startswith("http") else clean
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=HTTP_TIMEOUT_SECONDS,
            allow_redirects=True,
            stream=True,
        )
        chunks = []
        total = 0
        for chunk in resp.iter_content(chunk_size=4096):
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total >= MAX_HTML_BYTES:
                break
        body = b"".join(chunks).decode("utf-8", errors="ignore")

        title_m = re.search(r"<title[^>]*>(.*?)</title>", body, re.IGNORECASE | re.DOTALL)
        title = html_lib.unescape(re.sub(r"\s+", " ", title_m.group(1))).strip()[:160] if title_m else None

        desc_m = re.search(
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
            body,
            re.IGNORECASE | re.DOTALL,
        ) or re.search(
            r'<meta[^>]+content=["\'](.*?)["\'][^>]+name=["\']description["\']',
            body,
            re.IGNORECASE | re.DOTALL,
        )
        description = html_lib.unescape(re.sub(r"\s+", " ", desc_m.group(1))).strip()[:260] if desc_m else None

        return {
            "reachable": resp.status_code < 400,
            "final_url": resp.url,
            "title": title,
            "description": description,
        }
    except Exception:
        return {"reachable": False, "final_url": None, "title": None, "description": None}


def estimate_annualized_salary(salary_range: Optional[str]) -> Optional[str]:
    """
    Convert stated hourly, daily, weekly, or monthly pay into a transparent
    annualized note for quick sanity-checking. Returns None if already annual
    or not reliably parseable.
    """
    if not salary_range:
        return None
    text = salary_range.strip()
    lower = text.lower()
    if any(unit in lower for unit in ("year", "/yr", "annum", "lpa", "annual")):
        return None

    is_inr = any(sym in lower for sym in ("₹", "inr", "rs"))
    nums = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]
    if not nums:
        return None
    low = nums[0]
    high = nums[1] if len(nums) > 1 and nums[1] >= low else low

    multiplier = None
    basis = ""
    if any(u in lower for u in ("/hr", "per hour", "hourly", "an hour")):
        multiplier = 2080
        basis = "40 hrs/wk"
    elif any(u in lower for u in ("/day", "per day", "daily")):
        multiplier = 260
        basis = "5 days/wk"
    elif any(u in lower for u in ("/wk", "/week", "per week", "weekly")):
        multiplier = 52
        basis = "52 wks/yr"
    elif any(u in lower for u in ("/mo", "/month", "per month", "monthly", "p.m.")):
        multiplier = 12
        basis = "12 mos/yr"

    if not multiplier:
        return None

    ann_low = low * multiplier
    ann_high = high * multiplier
    if is_inr:
        if ann_low >= 100000:
            if ann_high != ann_low:
                return f"≈ ₹{ann_low / 100000:.2f}–{ann_high / 100000:.2f} LPA annualized ({basis})"
            return f"≈ ₹{ann_low / 100000:.2f} LPA annualized ({basis})"
        return f"≈ ₹{int(ann_low):,}/yr annualized ({basis})"

    cur = "£" if "£" in text or "gbp" in lower else "€" if "€" in text or "eur" in lower else "$"
    if ann_high != ann_low:
        return f"≈ {cur}{int(round(ann_low)):,}–{cur}{int(round(ann_high)):,}/yr annualized ({basis})"
    return f"≈ {cur}{int(round(ann_low)):,}/yr annualized ({basis})"


def search_salary_references(job_title: Optional[str], location: Optional[str] = None) -> List[Dict[str, str]]:
    """
    Fetch up to 3 public salary benchmark references for the stated job title
    (and optional location) via DuckDuckGo.
    """
    clean_title = (job_title or "").strip()
    if not clean_title:
        return []
    loc_hint = f" {location.strip()}" if location and location.strip().lower() not in ("remote", "unspecified") else ""
    query = f"{clean_title}{loc_hint} salary range glassdoor levels.fyi ambitionbox"
    refs: List[Dict[str, str]] = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=MAX_SALARY_REFS + 2):
                url = (r.get("href") or r.get("url") or "").strip()
                title = (r.get("title") or "").strip()
                snippet = (r.get("body") or "").strip()
                if not url or not title:
                    continue
                refs.append({"title": title, "url": url, "snippet": snippet})
                if len(refs) >= MAX_SALARY_REFS:
                    break
        return refs
    except Exception:
        return []


def _search_official_careers_fallback(domain: str, job_title: Optional[str]) -> List[Dict[str, str]]:
    clean = (domain or "").strip().lower()
    if not clean:
        return []
    query = f"site:{clean} {job_title or 'careers jobs'}"
    roles: List[Dict[str, str]] = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=MAX_SAMPLE_ROLES):
                url = (r.get("href") or r.get("url") or "").strip()
                title = (r.get("title") or "").strip()
                if url and title:
                    roles.append({"title": title[:110], "location": clean, "url": url})
        return roles
    except Exception:
        return []


def fetch_company_hiring_snapshot(
    company_name: Optional[str],
    confirmed_domains: List[str],
    job_title: Optional[str] = None,
    location: Optional[str] = None,
    salary_range: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Build a LinkedIn-style grounded company & role snapshot using confirmed
    domains only. Never invents employee counts or unverified open-role numbers.
    """
    primary_domain = confirmed_domains[0] if confirmed_domains else None
    slugs = _derive_ats_slugs(company_name, confirmed_domains) if confirmed_domains else []

    ats_res: Optional[Dict[str, Any]] = None
    web_meta: Optional[Dict[str, Any]] = None
    salary_refs: List[Dict[str, str]] = []

    with ThreadPoolExecutor(max_workers=3) as pool:
        fut_ats = pool.submit(probe_public_ats, slugs, job_title) if slugs else None
        fut_meta = pool.submit(probe_website_metadata, primary_domain) if primary_domain else None
        fut_sal = pool.submit(search_salary_references, job_title, location) if job_title else None

        if fut_ats:
            ats_res = fut_ats.result()
        if fut_meta:
            web_meta = fut_meta.result()
        if fut_sal:
            salary_refs = fut_sal.result()

    actively_hiring: Optional[bool] = None
    hiring_source: Optional[str] = None
    open_roles_count: Optional[int] = None
    sample_roles: List[Dict[str, str]] = []
    role_match_found: Optional[bool] = None
    matched_role: Optional[Dict[str, str]] = None

    if ats_res:
        actively_hiring = True
        hiring_source = ats_res["provider"]
        open_roles_count = ats_res["open_roles_count"]
        sample_roles = ats_res["sample_roles"]
        role_match_found = ats_res["role_match_found"]
        matched_role = ats_res["matched_role"]
    elif primary_domain:
        fallback_roles = _search_official_careers_fallback(primary_domain, job_title)
        if fallback_roles:
            actively_hiring = True
            hiring_source = "official_careers_search"
            sample_roles = fallback_roles
            role_match_found, matched_role = _match_role_in_list(job_title, fallback_roles)

    return {
        "company_name": company_name,
        "official_domain": primary_domain,
        "website_meta": web_meta,
        "actively_hiring": actively_hiring,
        "hiring_source": hiring_source,
        "open_roles_count": open_roles_count,
        "sample_roles": sample_roles,
        "role_match_found": role_match_found,
        "matched_role": matched_role,
        "salary_annualized_note": estimate_annualized_salary(salary_range),
        "salary_references": salary_refs,
    }
