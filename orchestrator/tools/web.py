"""Async web tools for scout agents.

Live tools:
- github_search: GitHub Repository Search API (unauthenticated, low rate).
- arxiv_search: arXiv Atom API (export.arxiv.org).

All tools are failure-tolerant: any network / parse / rate-limit error returns
an empty list so scout agents fall back to their LLM prompt path.
"""
import httpx
from defusedxml import ElementTree as ET

GITHUB_SEARCH_URL = "https://api.github.com/search/repositories"
ARXIV_API_URL = "https://export.arxiv.org/api/query"

_ATOM_NS = "{http://www.w3.org/2005/Atom}"
_USER_AGENT = "agentic-gtm-research-swarm/0.1"
_TIMEOUT = 15.0
_MAX_QUERY_TERMS = 8


def _normalize_query(query: str) -> str:
    """Collapse whitespace and cap length so arbitrary prompts make sane API queries."""
    return " ".join(query.split())[:256]


def _rank_score(index: int, total: int) -> float:
    """Rank-based relevance decay: first result 1.0, later results lower."""
    if total <= 1:
        return 1.0
    return round(max(0.0, 1.0 - index / total), 2)


async def github_search(
    query: str, max_results: int = 5, transport: httpx.AsyncBaseTransport | None = None
) -> list[dict]:
    """Search GitHub repositories for the query.

    Returns a list of ScoutFinding-compatible dicts (title, url, source,
    relevance_score, notes); [] on any error or when nothing matches.
    """
    clean = _normalize_query(query)
    if not clean:
        return []
    params: dict[str, str | int] = {"q": clean, "per_page": max_results}
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": _USER_AGENT,
    }
    try:
        async with httpx.AsyncClient(
            timeout=_TIMEOUT, follow_redirects=True, transport=transport
        ) as client:
            resp = await client.get(GITHUB_SEARCH_URL, params=params, headers=headers)
            resp.raise_for_status()
            items = resp.json().get("items", [])[:max_results]
    except (httpx.HTTPError, ValueError):
        return []

    findings = []
    for i, item in enumerate(items):
        findings.append(
            {
                "title": item.get("full_name") or item.get("name", ""),
                "url": item.get("html_url", ""),
                "source": "github",
                "relevance_score": _rank_score(i, len(items)),
                "notes": item.get("description") or "",
            }
        )
    return findings


async def arxiv_search(
    query: str, max_results: int = 5, transport: httpx.AsyncBaseTransport | None = None
) -> list[dict]:
    """Search the arXiv Atom API for papers matching the query.

    Space-separated terms are joined into an explicit AND query (capped at
    8 terms). Returns ScoutFinding-compatible dicts; [] on any error or when
    nothing matches.
    """
    terms = _normalize_query(query).split()[:_MAX_QUERY_TERMS]
    if not terms:
        return []
    search_query = " AND ".join(f"all:{term}" for term in terms)
    params: dict[str, str | int] = {
        "search_query": search_query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
    }
    try:
        async with httpx.AsyncClient(
            timeout=_TIMEOUT, follow_redirects=True, transport=transport
        ) as client:
            resp = await client.get(
                ARXIV_API_URL, params=params, headers={"User-Agent": _USER_AGENT}
            )
            resp.raise_for_status()
            root = ET.fromstring(resp.text)
    except (httpx.HTTPError, ET.ParseError):
        return []

    findings = []
    for i, entry in enumerate(root.findall(f"{_ATOM_NS}entry")):
        title = (entry.findtext(f"{_ATOM_NS}title") or "").strip()
        if not title:
            continue
        link = (entry.findtext(f"{_ATOM_NS}id") or "").strip()
        summary = (entry.findtext(f"{_ATOM_NS}summary") or "").strip()
        findings.append(
            {
                "title": title,
                "url": link,
                "source": "arxiv",
                "relevance_score": _rank_score(i, max(max_results, 1)),
                "notes": summary[:500],
            }
        )
    return findings


async def producthunt_search(
    query: str, max_results: int = 5, transport: httpx.AsyncBaseTransport | None = None
) -> list[dict]:
    """Product Hunt search.

    Planned: not yet implemented. Product Hunt's GraphQL API requires a
    developer token; until wired, returns [] so callers fall back to the
    LLM prompt path.
    """
    return []


async def blog_rss(
    query: str, max_results: int = 5, transport: httpx.AsyncBaseTransport | None = None
) -> list[dict]:
    """Company blog RSS fetch.

    Planned: not yet implemented. Requires a curated feed list per company;
    until wired, returns [] so callers fall back to the LLM prompt path.
    """
    return []
