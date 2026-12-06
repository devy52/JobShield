"""
Module: tools.search_tool
Purpose: Search web engines deterministically for a company's official website,
reviews/complaints, and social profiles (LinkedIn, Instagram, X/Twitter), plus
aggregate, canonicalize, rank, and cache multi-platform candidates for user
confirmation in Phase A discovery.
Inputs: Company name and optional UserContext with user-supplied links.
Outputs: Structured dicts containing filtered, canonicalized, deterministically
ranked candidate URLs/domains, snippets, and pre_confirmed flags.
Architecture fit: External web discovery layer used by POST /api/discover and
the verification agent loop (agent.orchestrator).
"""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from ddgs import DDGS  # pip install ddgs

# Explicit engine ordering prevents DDGS's backend="auto" random shuffle from
# returning different search backends across repeated runs for the same posting.
DDGS_TEXT_BACKENDS = "duckduckgo,brave,startpage,yahoo"
DDGS_FALLBACK_BACKENDS = "duckduckgo,yahoo,brave,mojeek"
DDGS_REGION = "wt-wt"
DDGS_SAFESEARCH = "moderate"
DISCOVERY_CACHE_TTL_SECONDS = 3600
DISCOVERY_MAX_WORKERS = 2

_COMPANY_SUFFIXES = {
    "inc",
    "incorporated",
    "llc",
    "ltd",
    "limited",
    "corp",
    "corporation",
    "co",
    "company",
    "pvt",
    "private",
    "plc",
    "gmbh",
    "technologies",
    "technology",
    "tech",
    "solutions",
    "labs",
    "group",
}

_REJECTED_SOCIAL_SEGMENTS = {
    "status",
    "p",
    "reel",
    "reels",
    "explore",
    "posts",
    "share",
    "sharer",
    "intent",
    "search",
    "hashtag",
    "jobs",
}

# Aggregators, social networks, and reference sites that appear for company
# searches but should NOT be treated as a company's own official website.
NON_OFFICIAL_DOMAIN_BLOCKLIST = {
    "linkedin.com",
    "indeed.com",
    "glassdoor.com",
    "glassdoor.co.in",
    "naukri.com",
    "foundit.in",
    "monster.com",
    "ziprecruiter.com",
    "simplyhired.com",
    "ambitionbox.com",
    "wellfound.com",
    "angel.co",
    "instagram.com",
    "twitter.com",
    "x.com",
    "facebook.com",
    "youtube.com",
    "tiktok.com",
    "reddit.com",
    "wikipedia.org",
    "crunchbase.com",
    "bloomberg.com",
    "comparably.com",
    "levels.fyi",
    "builtin.com",
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
}

SOCIAL_PLATFORM_CONFIG: Dict[str, Dict[str, Any]] = {
    "linkedin": {
        "query_suffix": "site:linkedin.com/company",
        "allowed_hosts": ("linkedin.com",),
        "base_url": "https://www.linkedin.com/company/",
    },
    "instagram": {
        "query_suffix": "site:instagram.com",
        "allowed_hosts": ("instagram.com",),
        "base_url": "https://www.instagram.com/",
    },
    "twitter": {
        "query_suffix": "(site:x.com OR site:twitter.com)",
        "allowed_hosts": ("x.com", "twitter.com"),
        "base_url": "https://x.com/",
    },
}

_DISCOVERY_CACHE_LOCK = threading.Lock()
# Cache stores raw web candidates (official_sites, linkedin, instagram, twitter, search_errors)
# keyed by normalized lowercase company name; user-provided inputs are merged cleanly per call.
_DISCOVERY_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def clear_discovery_cache() -> None:
    """Clear the in-memory company discovery TTL cache (primarily for tests)."""
    with _DISCOVERY_CACHE_LOCK:
        _DISCOVERY_CACHE.clear()


def _normalize_domain(url_or_domain: str) -> str:
    raw = (url_or_domain or "").strip().lower()
    if not raw:
        return ""
    if "://" in raw:
        netloc = urlparse(raw).netloc.lower()
    else:
        netloc = raw.split("/")[0].split("?")[0].split("#")[0]
    netloc = netloc.split("@")[-1].split(":")[0]
    return re.sub(r"^(www|m|mobile)\.", "", netloc)


def _normalize_company_key(company_name: str) -> str:
    """Return compact alphanumeric brand core with common corporate suffixes stripped."""
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", (company_name or "").lower()).strip()
    tokens = [tok for tok in cleaned.split() if tok and tok not in _COMPANY_SUFFIXES]
    if not tokens:
        tokens = [tok for tok in cleaned.split() if tok]
    return "".join(tokens)


def _normalize_social_input(value: str, platform: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    if raw.startswith("http://") or raw.startswith("https://"):
        canonical = _canonicalize_social_url(raw, platform)
        return canonical or raw
    if "." in raw and "/" in raw:
        candidate = f"https://{raw}"
        canonical = _canonicalize_social_url(candidate, platform)
        return canonical or candidate
    handle = raw.lstrip("@").strip("/")
    base = SOCIAL_PLATFORM_CONFIG.get(platform, {}).get("base_url", "https://")
    return f"{base}{handle}" if handle else ""


def _canonicalize_social_url(url: str, platform: str) -> Optional[str]:
    """
    Canonicalize a social URL (strip query/fragment/trailing slash, normalize mobile/www
    subdomains, map twitter.com -> x.com) and reject non-profile subpages like posts/statuses.
    """
    raw = (url or "").strip()
    if not raw:
        return None
    if "://" not in raw:
        raw = f"https://{raw}"
    parsed = urlparse(raw)
    host = re.sub(r"^(www|m|mobile)\.", "", (parsed.netloc or "").lower().split(":")[0])

    cfg = SOCIAL_PLATFORM_CONFIG.get(platform)
    if not cfg:
        return None
    if not any(host == h or host.endswith(f".{h}") for h in cfg["allowed_hosts"]):
        return None

    segments = [seg for seg in (parsed.path or "").split("/") if seg]
    if not segments:
        return None

    lower_segments = [seg.lower() for seg in segments]
    if any(seg in _REJECTED_SOCIAL_SEGMENTS for seg in lower_segments):
        return None

    if platform == "linkedin":
        # Reject individual profiles (/in/...) and require a company/school page slug.
        if lower_segments[0] in {"in", "pub", "jobs", "feed", "pulse"}:
            return None
        if lower_segments[0] in {"company", "school"}:
            if len(segments) < 2:
                return None
            clean_path = f"/{lower_segments[0]}/{segments[1]}"
        else:
            clean_path = f"/{segments[0]}"
        return f"https://www.linkedin.com{clean_path}"

    if platform == "instagram":
        clean_path = f"/{segments[0]}"
        return f"https://www.instagram.com{clean_path}"

    # twitter / x.com -> unify onto https://x.com/<handle>
    if lower_segments[0] in {"i", "home", "explore", "messages", "notifications", "settings"}:
        return None
    return f"https://x.com/{segments[0]}"


def _is_non_official_domain(domain: str) -> bool:
    dom = _normalize_domain(domain)
    if not dom:
        return True
    return any(dom == blocked or dom.endswith(f".{blocked}") for blocked in NON_OFFICIAL_DOMAIN_BLOCKLIST)


def _ddgs_text(query: str, max_results: int) -> List[Dict[str, Any]]:
    """
    Execute a DDGS text search using deterministic engine ordering + fixed region,
    retrying once cleanly against fallback engine ordering if rate-limited or empty.
    """
    last_exc: Optional[Exception] = None
    for idx, backend in enumerate((DDGS_TEXT_BACKENDS, DDGS_FALLBACK_BACKENDS)):
        try:
            with DDGS() as ddgs:
                results = list(
                    ddgs.text(
                        query,
                        max_results=max_results,
                        region=DDGS_REGION,
                        safesearch=DDGS_SAFESEARCH,
                        backend=backend,
                    )
                )
            if results:
                return results
        except Exception as exc:
            last_exc = exc
        if idx == 0:
            time.sleep(0.35)
    if last_exc is not None:
        raise last_exc
    return []


def _rank_official_results(company_name: str, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Sort candidate official website domains deterministically by brand alignment."""
    brand_core = _normalize_company_key(company_name)

    def _sort_key(item: Dict[str, Any]) -> Tuple[int, int, int, str]:
        dom = (item.get("domain") or "").lower()
        dom_label = dom.split(".")[0] if dom else ""
        dom_compact = re.sub(r"[^a-z0-9]", "", dom_label)
        exact_core = 0 if (brand_core and dom_compact == brand_core) else 1
        contains_brand = 0 if (brand_core and (brand_core in dom_compact or brand_core in dom)) else 1
        return (exact_core, contains_brand, len(dom), dom)

    return sorted(items, key=_sort_key)


def _rank_social_results(company_name: str, platform: str, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Sort canonicalized social URLs deterministically by brand handle match."""
    brand_core = _normalize_company_key(company_name)

    def _sort_key(item: Dict[str, Any]) -> Tuple[int, int, int, str]:
        url = (item.get("url") or "").lower()
        parsed = urlparse(url)
        segs = [s for s in parsed.path.split("/") if s]
        handle = segs[-1] if segs else ""
        handle_compact = re.sub(r"[^a-z0-9]", "", handle)
        exact_slug = 0 if (brand_core and handle_compact == brand_core) else 1
        contains_brand = 0 if (brand_core and brand_core in handle_compact) else 1
        if platform == "linkedin":
            official_company_path = 0 if (len(segs) >= 2 and segs[0] == "company") else 1
            return (official_company_path, exact_slug, contains_brand, url)
        return (exact_slug, contains_brand, len(segs), url)

    return sorted(items, key=_sort_key)


def search_official_domain(company_name: str, max_results: int = 6) -> dict:
    """
    Search for a company's official careers/website domain, filtering out job
    boards, social networks, and review aggregators, sorted deterministically.
    """
    company_name = (company_name or "").strip()
    if not company_name:
        return {"query": None, "candidate_domains": [], "results": [], "search_failed": True, "error": "empty company name"}

    query = f"{company_name} official website careers"
    seen_domains = set()
    items: List[Dict[str, Any]] = []
    try:
        for r in _ddgs_text(query, max_results=max_results + 2):
            url = r.get("href") or r.get("url")
            if not url:
                continue
            netloc = _normalize_domain(url)
            if not netloc or _is_non_official_domain(netloc):
                continue
            if netloc not in seen_domains:
                seen_domains.add(netloc)
                items.append(
                    {
                        "domain": netloc,
                        "url": url,
                        "title": r.get("title") or netloc,
                        "snippet": r.get("body") or "",
                    }
                )
        ranked = _rank_official_results(company_name, items)[:max_results]
        domains = [entry["domain"] for entry in ranked]
        return {
            "query": query,
            "candidate_domains": domains,
            "results": ranked,
            "search_failed": False,
        }
    except Exception as e:
        return {
            "query": query,
            "candidate_domains": [],
            "results": [],
            "search_failed": True,
            "error": str(e),
        }


def search_company_reviews(company_name: str, max_results: int = 5) -> dict:
    """
    Surfaces public complaint/review snippets mentioning this company alongside
    'scam'. Returns raw snippets for the synthesis step to reason over.
    """
    company_name = (company_name or "").strip()
    if not company_name:
        return {"query": None, "results": [], "search_failed": True, "error": "empty company name"}

    query = f"{company_name} reviews scam complaints"
    try:
        results = _ddgs_text(query, max_results=max_results)
        snippets = [
            {"title": r.get("title"), "url": r.get("href") or r.get("url"), "snippet": r.get("body")}
            for r in results
        ]
        return {"query": query, "results": snippets, "search_failed": False}
    except Exception as e:
        return {"query": query, "results": [], "search_failed": True, "error": str(e)}


def search_social_profile(company_name: str, platform: str, max_results: int = 3) -> dict:
    """
    Search deterministically for a company's profile page on a specific social
    platform ('linkedin', 'instagram', or 'twitter'), canonicalizing URLs and
    sorting candidates consistently for user confirmation.
    """
    company_name = (company_name or "").strip()
    cfg = SOCIAL_PLATFORM_CONFIG.get(platform)
    if not cfg:
        return {"query": None, "platform": platform, "results": [], "search_failed": True, "error": f"unsupported platform {platform}"}
    if not company_name:
        return {"query": None, "platform": platform, "results": [], "search_failed": True, "error": "empty company name"}

    query = f"{company_name} {cfg['query_suffix']}"
    matches: List[Dict[str, Any]] = []
    seen_urls = set()
    try:
        for r in _ddgs_text(query, max_results=max_results + 4):
            url = (r.get("href") or r.get("url") or "").strip()
            clean_url = _canonicalize_social_url(url, platform)
            if not clean_url:
                continue
            norm_key = clean_url.rstrip("/").lower()
            if norm_key in seen_urls:
                continue
            seen_urls.add(norm_key)
            matches.append(
                {
                    "url": clean_url,
                    "title": r.get("title") or clean_url,
                    "snippet": r.get("body") or "",
                }
            )
        ranked = _rank_social_results(company_name, platform, matches)[:max_results]
        return {"query": query, "platform": platform, "results": ranked, "search_failed": False}
    except Exception as e:
        return {"query": query, "platform": platform, "results": [], "search_failed": True, "error": str(e)}


def search_social_presence(company_name: str, max_results: int = 5) -> dict:
    """
    SHALLOW PRESENCE CHECK ONLY -- confirms whether a LinkedIn company page turns
    up in search results for this company name. Preserved for backwards compatibility
    with existing orchestrator tool schemas.
    """
    res = search_social_profile(company_name, "linkedin", max_results=max_results)
    urls = [item["url"] for item in res.get("results", [])]
    return {
        "query": res.get("query"),
        "linkedin_present": len(urls) > 0,
        "linkedin_urls": urls,
        "search_failed": res.get("search_failed", False),
        **({"error": res["error"]} if "error" in res else {}),
    }


def _fetch_web_discovery(clean_name: str) -> Dict[str, Any]:
    """Run web discovery for `clean_name`, consulting a 1-hour in-memory TTL cache."""
    cache_key = clean_name.lower()
    now = time.monotonic()
    with _DISCOVERY_CACHE_LOCK:
        cached = _DISCOVERY_CACHE.get(cache_key)
        if cached and (now - cached[0]) < DISCOVERY_CACHE_TTL_SECONDS:
            return deepcopy(cached[1])

    search_errors: List[str] = []
    # Cap concurrency at 2 workers so 4 parallel DDGS requests don't trip IP bursts.
    with ThreadPoolExecutor(max_workers=DISCOVERY_MAX_WORKERS) as pool:
        fut_site = pool.submit(search_official_domain, clean_name, 5)
        fut_li = pool.submit(search_social_profile, clean_name, "linkedin", 3)
        site_res = fut_site.result()
        li_res = fut_li.result()

        fut_ig = pool.submit(search_social_profile, clean_name, "instagram", 3)
        fut_tw = pool.submit(search_social_profile, clean_name, "twitter", 3)
        ig_res = fut_ig.result()
        tw_res = fut_tw.result()

    web_official: List[Dict[str, Any]] = []
    if site_res.get("search_failed"):
        search_errors.append(f"official_site: {site_res.get('error', 'failed')}")
    else:
        seen_domains = set()
        for item in site_res.get("results", [])[:4]:
            dom = _normalize_domain(item.get("domain", ""))
            if dom and dom not in seen_domains:
                seen_domains.add(dom)
                web_official.append(
                    {
                        "domain": dom,
                        "url": item.get("url") or f"https://{dom}",
                        "title": item.get("title") or dom,
                        "snippet": item.get("snippet") or "",
                        "source": "web",
                        "pre_confirmed": False,
                    }
                )
        web_official = _rank_official_results(clean_name, web_official)

    web_socials: Dict[str, List[Dict[str, Any]]] = {"linkedin": [], "instagram": [], "twitter": []}
    for plat, res in (("linkedin", li_res), ("instagram", ig_res), ("twitter", tw_res)):
        if res.get("search_failed"):
            search_errors.append(f"{plat}: {res.get('error', 'failed')}")
            continue
        seen_urls = set()
        raw_plat_items: List[Dict[str, Any]] = []
        for item in res.get("results", [])[:3]:
            raw_url = item.get("url", "")
            canonical = _canonicalize_social_url(raw_url, plat) or raw_url
            norm = canonical.rstrip("/").lower()
            if canonical and norm not in seen_urls:
                seen_urls.add(norm)
                raw_plat_items.append(
                    {
                        "url": canonical,
                        "title": item.get("title") or canonical,
                        "snippet": item.get("snippet") or "",
                        "source": "web",
                        "pre_confirmed": False,
                    }
                )
        web_socials[plat] = _rank_social_results(clean_name, plat, raw_plat_items)

    payload = {
        "official_sites": web_official,
        "linkedin": web_socials["linkedin"],
        "instagram": web_socials["instagram"],
        "twitter": web_socials["twitter"],
        "search_errors": search_errors,
    }

    has_any_candidate = bool(
        web_official or web_socials["linkedin"] or web_socials["instagram"] or web_socials["twitter"]
    )
    # Only cache when discovery succeeded or surfaced results, so transient rate-limits recover.
    if has_any_candidate and len(search_errors) < 4:
        with _DISCOVERY_CACHE_LOCK:
            _DISCOVERY_CACHE[cache_key] = (time.monotonic(), deepcopy(payload))

    return payload


def discover_company_footprint(company_name: Optional[str], user_context: Optional[Any] = None) -> dict:
    """
    Discover candidate official website and social profiles (LinkedIn, Instagram,
    X/Twitter) for a company name, merging any user-supplied entries first with
    pre_confirmed=True and deterministically ranked web results with pre_confirmed=False.
    """
    clean_name = (company_name or "").strip()
    known_domain = _normalize_domain(getattr(user_context, "known_domain", "") or "")
    known_linkedin = _normalize_social_input(getattr(user_context, "known_linkedin", "") or "", "linkedin")
    known_instagram = _normalize_social_input(getattr(user_context, "known_instagram", "") or "", "instagram")
    known_twitter = _normalize_social_input(getattr(user_context, "known_twitter", "") or "", "twitter")

    official_items: List[Dict[str, Any]] = []
    if known_domain:
        official_items.append(
            {
                "domain": known_domain,
                "url": f"https://{known_domain}",
                "title": f"{known_domain} (provided by you)",
                "snippet": "Entered directly by user",
                "source": "user",
                "pre_confirmed": True,
            }
        )

    social_items: Dict[str, List[Dict[str, Any]]] = {"linkedin": [], "instagram": [], "twitter": []}
    for plat, user_url in (("linkedin", known_linkedin), ("instagram", known_instagram), ("twitter", known_twitter)):
        if user_url:
            social_items[plat].append(
                {
                    "url": user_url,
                    "title": f"{plat.title()} (provided by you)",
                    "snippet": "Entered directly by user",
                    "source": "user",
                    "pre_confirmed": True,
                }
            )

    if not clean_name:
        return {
            "official_sites": official_items,
            "linkedin": social_items["linkedin"],
            "instagram": social_items["instagram"],
            "twitter": social_items["twitter"],
            "search_errors": [],
        }

    web_data = _fetch_web_discovery(clean_name)

    seen_domains = {item["domain"] for item in official_items}
    for item in web_data["official_sites"]:
        if item["domain"] not in seen_domains:
            seen_domains.add(item["domain"])
            official_items.append(item)

    for plat in ("linkedin", "instagram", "twitter"):
        seen_urls = {item["url"].rstrip("/").lower() for item in social_items[plat]}
        for item in web_data[plat]:
            norm = item["url"].rstrip("/").lower()
            if norm not in seen_urls:
                seen_urls.add(norm)
                social_items[plat].append(item)

    return {
        "official_sites": official_items,
        "linkedin": social_items["linkedin"],
        "instagram": social_items["instagram"],
        "twitter": social_items["twitter"],
        "search_errors": list(web_data["search_errors"]),
    }
