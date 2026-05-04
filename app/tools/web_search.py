from __future__ import annotations
import os
import httpx
from urllib.parse import urlparse

BRAVE_API_KEY = os.getenv("BRAVE_API_KEY", "")
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")

# ── Source trust classification ───────────────────────────────────────────────

# Always blocked: forums, social media, anonymous community platforms
_EXCLUDED_ROOTS: frozenset[str] = frozenset({
    "reddit.com", "old.reddit.com",
    "twitter.com", "x.com",
    "instagram.com",
    "facebook.com", "fb.com",
    "tiktok.com",
    "pinterest.com",
    "youtube.com", "youtu.be",
    "linkedin.com",
    "medium.com",
    "substack.com",
    "tumblr.com",
    "discord.com",
    "telegram.org", "t.me",
    "quora.com",
    "snapchat.com",
    "threads.net",
    "weibo.com",
    "4chan.org",
})

# High trust: academic publishers, international government/intergovernmental orgs
# Key: full hostname or root domain; Value: source_type
_HIGH_TRUST: dict[str, str] = {
    # Academic databases & preprints
    "pubmed.ncbi.nlm.nih.gov": "academic",
    "ncbi.nlm.nih.gov": "academic",
    "arxiv.org": "academic",
    "doi.org": "academic",
    "cochranelibrary.com": "academic",
    "jstor.org": "academic",
    # Major publishers
    "nature.com": "academic",
    "science.org": "academic",
    "cell.com": "academic",
    "thelancet.com": "academic",
    "nejm.org": "academic",
    "bmj.com": "academic",
    "jamanetwork.com": "academic",
    "springer.com": "academic",
    "link.springer.com": "academic",
    "wiley.com": "academic",
    "onlinelibrary.wiley.com": "academic",
    "sciencedirect.com": "academic",
    "elsevier.com": "academic",
    "tandfonline.com": "academic",
    "ieee.org": "academic",
    "acm.org": "academic",
    "dl.acm.org": "academic",
    "plos.org": "academic",
    "mdpi.com": "academic",
    "frontiersin.org": "academic",
    "oup.com": "academic",
    "academic.oup.com": "academic",
    "cambridge.org": "academic",
    "karger.com": "academic",
    "liebertpub.com": "academic",
    "sagepub.com": "academic",
    # Intergovernmental / international bodies
    "who.int": "government",
    "un.org": "government",
    "worldbank.org": "government",
    "imf.org": "government",
    "oecd.org": "government",
    "europa.eu": "government",
    "eurostat.ec.europa.eu": "government",
    "unicef.org": "government",
    "fao.org": "government",
    "iaea.org": "government",
}

# Medium trust: reputable news, established research/consulting orgs
_MEDIUM_TRUST: dict[str, str] = {
    "reuters.com": "news",
    "apnews.com": "news",
    "bbc.com": "news",
    "bbc.co.uk": "news",
    "nytimes.com": "news",
    "washingtonpost.com": "news",
    "economist.com": "news",
    "ft.com": "news",
    "wsj.com": "news",
    "bloomberg.com": "news",
    "theguardian.com": "news",
    "sciencenews.org": "news",
    "scientificamerican.com": "news",
    "statnews.com": "news",
    "healthline.com": "news",
    "webmd.com": "news",
    "mayoclinic.org": "institutional",
    "clevelandclinic.org": "institutional",
    "statista.com": "institutional",
    "mckinsey.com": "institutional",
    "deloitte.com": "institutional",
    "pwc.com": "institutional",
    "kpmg.com": "institutional",
    "gartner.com": "institutional",
    "idc.com": "institutional",
    "rand.org": "institutional",
    "pewresearch.org": "institutional",
    "brookings.edu": "institutional",
    "cfr.org": "institutional",
}

_TRUST_SCORES: dict[str, float] = {"high": 0.9, "medium": 0.6, "low": 0.3, "excluded": 0.0}
_TRUST_ORDER: dict[str, int] = {"excluded": -1, "low": 0, "medium": 1, "high": 2}


def _root_domain(host: str) -> str:
    parts = host.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def classify_source(url: str) -> tuple[str, str, float]:
    """Return (source_type, trust_level, trust_score) for a URL.

    trust_level: 'high' | 'medium' | 'low' | 'excluded'
    """
    try:
        host = urlparse(url).hostname or ""
    except Exception:
        return "web", "low", 0.3

    root = _root_domain(host)

    if root in _EXCLUDED_ROOTS or host in _EXCLUDED_ROOTS:
        return "excluded", "excluded", 0.0

    # Exact / subdomain match in high-trust map
    for domain, src_type in _HIGH_TRUST.items():
        if host == domain or host.endswith("." + domain):
            return src_type, "high", 0.9

    # Country-code .gov / .edu TLDs (e.g. nih.gov, cdc.gov, university.edu)
    tld = host.rsplit(".", 1)[-1] if "." in host else ""
    second_level = host.rsplit(".", 2)[-2] if host.count(".") >= 2 else ""
    if tld == "gov" or second_level in ("gov", "gc"):  # .gov, .gov.uk, .gc.ca
        return "government", "high", 0.9
    if tld in ("edu", "ac"):
        return "academic", "high", 0.85

    # Medium-trust map
    for domain, src_type in _MEDIUM_TRUST.items():
        if host == domain or host.endswith("." + domain):
            return src_type, "medium", 0.6

    return "web", "low", 0.3


def filter_and_rank(results: list[dict]) -> list[dict]:
    """Remove excluded sources, attach trust metadata, sort by trust_score desc."""
    min_trust = os.getenv("WEB_SEARCH_MIN_TRUST", "low")
    min_level = _TRUST_ORDER.get(min_trust, 0)

    enriched: list[dict] = []
    for r in results:
        src_type, trust_level, trust_score = classify_source(r.get("url", ""))
        level_val = _TRUST_ORDER.get(trust_level, 0)
        if level_val < 0:  # always exclude
            continue
        if level_val < min_level:
            continue
        enriched.append({
            **r,
            "source_type": src_type,
            "trust_level": trust_level,
            "confidence": trust_score,
        })

    enriched.sort(key=lambda x: x["confidence"], reverse=True)
    return enriched


# ── Search providers ──────────────────────────────────────────────────────────

_FETCH_COUNT = 10  # fetch more to compensate for filtering


async def search(query: str) -> list[dict]:
    """Return list of {title, summary, url} filtered and ranked by source trust."""
    if SERPER_API_KEY:
        raw = await _serper_search(query)
    elif BRAVE_API_KEY:
        raw = await _brave_search(query)
    else:
        raw = _mock_search(query)
    return filter_and_rank(raw)


async def _serper_search(query: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
            json={"q": query, "num": _FETCH_COUNT},
        )
        resp.raise_for_status()
        data = resp.json()
    return [
        {"title": item.get("title", ""), "summary": item.get("snippet", ""), "url": item.get("link", "")}
        for item in data.get("organic", [])
    ]


async def _brave_search(query: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            "https://api.search.brave.com/res/v1/web/search",
            headers={"Accept": "application/json", "X-Subscription-Token": BRAVE_API_KEY},
            params={"q": query, "count": _FETCH_COUNT},
        )
        resp.raise_for_status()
        data = resp.json()
    return [
        {"title": item.get("title", ""), "summary": item.get("description", ""), "url": item.get("url", "")}
        for item in data.get("web", {}).get("results", [])
    ]


def _mock_search(query: str) -> list[dict]:
    return [
        {
            "title": f"[Mock] Result for: {query}",
            "summary": f"Mock result for '{query}'. Configure SERPER_API_KEY or BRAVE_API_KEY for real results.",
            "url": f"https://example.com/search?q={query.replace(' ', '+')}",
        }
    ]
