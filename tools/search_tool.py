"""
Module: tools.search_tool
Purpose: Search DuckDuckGo for a company's official website, reviews/complaints,
and social profiles (LinkedIn, Instagram, X/Twitter), plus aggregate multi-platform
candidates for user confirmation in Phase A discovery.
Inputs: Company name and optional UserContext with user-supplied links.
Outputs: Structured dicts containing filtered candidate URLs/domains, snippets,
and pre_confirmed flags.
Architecture fit: External web discovery layer used by POST /api/discover and
the verification agent loop (agent.orchestrator).
"""

from concurrent.futures import ThreadPoolExecutor
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from ddgs import DDGS  # pip install ddgs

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


def _normalize_domain(url_or_domain: str) -> str:
    raw = (url_or_domain or "").strip().lower()
    if not raw:
        return ""
    if "://" in raw:
        netloc = urlparse(raw).netloc.lower()
    else:
        netloc = raw.split("/")[0].split("?")[0].split("#")[0]
    netloc = netloc.split("@")[-1].split(":")[0]
    return re.sub(r"^www\.", "", netloc)


def _normalize_social_input(value: str, platform: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    if raw.startswith("http://") or raw.startswith("https://"):
        return raw
    if "." in raw and "/" in raw:
        return f"https://{raw}"
    handle = raw.lstrip("@").strip("/")
    base = SOCIAL_PLATFORM_CONFIG.get(platform, {}).get("base_url", "https://")
    return f"{base}{handle}" if handle else ""


def _is_non_official_domain(domain: str) -> bool:
    dom = _normalize_domain(domain)
    if not dom:
        return True
    return any(dom == blocked or dom.endswith(f".{blocked}") for blocked in NON_OFFICIAL_DOMAIN_BLOCKLIST)


def search_official_domain(company_name: str, max_results: int = 6) -> dict:
    """
    Search for a company's official careers/website domain, filtering out job
    boards, social networks, and review aggregators.
    """
    company_name = (company_name or "").strip()
    if not company_name:
        return {"query": None, "candidate_domains": [], "results": [], "search_failed": True, "error": "empty company name"}

    query = f"{company_name} official website careers"
    domains: List[str] = []
    items: List[Dict[str, Any]] = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                url = r.get("href") or r.get("url")
                if not url:
                    continue
                netloc = _normalize_domain(url)
                if not netloc or _is_non_official_domain(netloc):
                    continue
                if netloc not in domains:
                    domains.append(netloc)
                    items.append(
                        {
                            "domain": netloc,
                            "url": url,
                            "title": r.get("title") or netloc,
                            "snippet": r.get("body") or "",
                        }
                    )
        return {
            "query": query,
            "candidate_domains": domains,
            "results": items,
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
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
        snippets = [
            {"title": r.get("title"), "url": r.get("href") or r.get("url"), "snippet": r.get("body")}
            for r in results
        ]
        return {"query": query, "results": snippets, "search_failed": False}
    except Exception as e:
        return {"query": query, "results": [], "search_failed": True, "error": str(e)}


def search_social_profile(company_name: str, platform: str, max_results: int = 3) -> dict:
    """
    Search DuckDuckGo for a company's profile page on a specific social platform
    ('linkedin', 'instagram', or 'twitter'). Returns candidate URLs and snippets
    for user confirmation rather than auto-trusting identity.
    """
    company_name = (company_name or "").strip()
    cfg = SOCIAL_PLATFORM_CONFIG.get(platform)
    if not cfg:
        return {"query": None, "platform": platform, "results": [], "search_failed": True, "error": f"unsupported platform {platform}"}
    if not company_name:
        return {"query": None, "platform": platform, "results": [], "search_failed": True, "error": "empty company name"}

    query = f"{company_name} {cfg['query_suffix']}"
    allowed_hosts = cfg["allowed_hosts"]
    matches: List[Dict[str, Any]] = []
    seen_urls = set()
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results + 2):
                url = (r.get("href") or r.get("url") or "").strip()
                if not url:
                    continue
                host = _normalize_domain(url)
                if not any(host == h or host.endswith(f".{h}") for h in allowed_hosts):
                    continue
                clean_url = url.split("?")[0]
                if clean_url in seen_urls:
                    continue
                seen_urls.add(clean_url)
                matches.append(
                    {
                        "url": clean_url,
                        "title": r.get("title") or clean_url,
                        "snippet": r.get("body") or "",
                    }
                )
                if len(matches) >= max_results:
                    break
        return {"query": query, "platform": platform, "results": matches, "search_failed": False}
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


def discover_company_footprint(company_name: Optional[str], user_context: Optional[Any] = None) -> dict:
    """
    Discover candidate official website and social profiles (LinkedIn, Instagram,
    X/Twitter) for a company name, merging any user-supplied entries first with
    pre_confirmed=True and web search results with pre_confirmed=False.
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

    search_errors: List[str] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        fut_site = pool.submit(search_official_domain, clean_name, 5)
        fut_li = pool.submit(search_social_profile, clean_name, "linkedin", 3)
        fut_ig = pool.submit(search_social_profile, clean_name, "instagram", 3)
        fut_tw = pool.submit(search_social_profile, clean_name, "twitter", 3)

        site_res = fut_site.result()
        li_res = fut_li.result()
        ig_res = fut_ig.result()
        tw_res = fut_tw.result()

    if site_res.get("search_failed"):
        search_errors.append(f"official_site: {site_res.get('error', 'failed')}")
    else:
        seen_domains = {item["domain"] for item in official_items}
        for item in site_res.get("results", [])[:4]:
            dom = item.get("domain", "")
            if dom and dom not in seen_domains:
                seen_domains.add(dom)
                official_items.append(
                    {
                        "domain": dom,
                        "url": item.get("url") or f"https://{dom}",
                        "title": item.get("title") or dom,
                        "snippet": item.get("snippet") or "",
                        "source": "web",
                        "pre_confirmed": False,
                    }
                )

    for plat, res in (("linkedin", li_res), ("instagram", ig_res), ("twitter", tw_res)):
        if res.get("search_failed"):
            search_errors.append(f"{plat}: {res.get('error', 'failed')}")
            continue
        seen_urls = {item["url"].rstrip("/").lower() for item in social_items[plat]}
        for item in res.get("results", [])[:3]:
            url = item.get("url", "")
            norm = url.rstrip("/").lower()
            if url and norm not in seen_urls:
                seen_urls.add(norm)
                social_items[plat].append(
                    {
                        "url": url,
                        "title": item.get("title") or url,
                        "snippet": item.get("snippet") or "",
                        "source": "web",
                        "pre_confirmed": False,
                    }
                )

    return {
        "official_sites": official_items,
        "linkedin": social_items["linkedin"],
        "instagram": social_items["instagram"],
        "twitter": social_items["twitter"],
        "search_errors": search_errors,
    }
