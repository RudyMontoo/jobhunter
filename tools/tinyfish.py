"""
tools/tinyfish.py
Wrapper around TinyFish Search and Fetch APIs.

Real endpoints (as of May 2026):
  Fetch:  POST https://api.fetch.tinyfish.ai
          Body: {"urls": ["<url1>", ...]}   (up to 10 URLs per call)
          Auth: X-API-Key header

  Search: GET  https://api.search.tinyfish.ai?query=<q>&location=IN&language=en
          Auth: X-API-Key header

Public aliases used throughout codebase:
  search(query, config, max_results)  → list[dict]   (each has url, title, snippet)
  fetch(url, config)                  → str | None    (clean Markdown content)
"""

import httpx
import os
from typing import Optional


FETCH_URL  = "https://api.fetch.tinyfish.ai"
SEARCH_URL = "https://api.search.tinyfish.ai"

# Module-level config cache (set by scanner on startup)
_config: dict = {}


def _get_api_key(config: dict) -> str:
    key = config.get("tinyfish_api_key") or os.getenv("TINYFISH_API_KEY", "")
    if not key or key == "YOUR_TINYFISH_API_KEY":
        raise ValueError(
            "TinyFish API key not set. Update config/config.yaml or set TINYFISH_API_KEY env var."
        )
    return key


def _headers(api_key: str) -> dict:
    return {
        "X-API-Key": api_key,
        "Content-Type": "application/json",
    }


# ── PRIMARY API: search() ─────────────────────────────────────────────────

def search(query: str, config: dict, max_results: int = 10) -> list[dict]:
    """
    Use TinyFish Search to find pages matching a query.
    Returns a list of result dicts with: title, url, snippet.

    Each result URL points to a static detail page (not a SPA listing page),
    making it safe to fetch and extract content from.
    """
    api_key = _get_api_key(config)
    params = {
        "query": query,
        "location": "IN",
        "language": "en",
    }
    try:
        resp = httpx.get(
            SEARCH_URL,
            params=params,
            headers=_headers(api_key),
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        # API returns {"results": [...]} or a top-level list
        results = data.get("results", data) if isinstance(data, dict) else data
        if not isinstance(results, list):
            return []
        # Normalise: ensure each result has 'url' key
        normalised = []
        for r in results[:max_results]:
            if isinstance(r, dict):
                url = r.get("url") or r.get("link") or r.get("href", "")
                if url:
                    normalised.append({
                        "url":     url,
                        "title":   r.get("title", ""),
                        "snippet": r.get("snippet") or r.get("description", ""),
                    })
        return normalised
    except httpx.HTTPStatusError as e:
        print(f"[TinyFish Search] HTTP {e.response.status_code}: {e.response.text[:200]}")
        return []
    except Exception as e:
        print(f"[TinyFish Search] Error: {e}")
        return []


# ── PRIMARY API: fetch() ──────────────────────────────────────────────────

def fetch(url: str, config: dict) -> Optional[str]:
    """
    Use TinyFish Fetch to retrieve clean Markdown content from a URL.
    Does a real browser render — strips nav bars, cookie banners, JS junk.
    Returns clean Markdown string or None on failure.

    Best used on INDIVIDUAL listing detail pages (static/SSR), NOT SPA index pages.
    """
    api_key = _get_api_key(config)
    payload = {"urls": [url]}

    try:
        resp = httpx.post(
            FETCH_URL,
            json=payload,
            headers=_headers(api_key),
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()

        # TinyFish Fetch returns: {"results": [{"url":..., "text":..., "title":...}]}
        results = data.get("results") if isinstance(data, dict) else data
        if isinstance(results, list) and results:
            item = results[0]
            return (
                item.get("text")
                or item.get("markdown")
                or item.get("content")
                or item.get("html")
            )
        # Fallback: bare dict
        if isinstance(data, dict):
            return data.get("text") or data.get("markdown") or data.get("content")
        return None

    except httpx.HTTPStatusError as e:
        print(f"[TinyFish Fetch] HTTP {e.response.status_code} for {url}: {e.response.text[:200]}")
        return None
    except Exception as e:
        print(f"[TinyFish Fetch] Error fetching {url}: {e}")
        return None


# ── BACKWARD-COMPAT ALIASES ───────────────────────────────────────────────

def search_jobs(query: str, config: dict, num_results: int = 10) -> list[dict]:
    """Backward-compatible alias for search()."""
    return search(query, config, max_results=num_results)


def fetch_page(url: str, config: dict) -> Optional[str]:
    """Backward-compatible alias for fetch()."""
    return fetch(url, config)
