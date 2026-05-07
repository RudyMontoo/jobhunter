"""tools/tinyfish.py — TinyFish Search + Fetch wrapper"""
import httpx
import yaml
from pathlib import Path

with open(Path(__file__).parent.parent / "config/config.yaml") as f:
    CFG = yaml.safe_load(f)

API_KEY = CFG["tinyfish_api_key"]
HEADERS = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}

SEARCH_URL = "https://api.tinyfish.ai/api/v1/search"
FETCH_URL  = "https://api.tinyfish.ai/api/v1/fetch"


def search(query: str, max_results: int = 10) -> list[dict]:
    """Search the web, return list of {title, url, snippet}"""
    resp = httpx.post(
        SEARCH_URL,
        headers=HEADERS,
        json={"query": query, "max_results": max_results},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    return data.get("results", [])


def fetch(url: str) -> str:
    """Fetch a URL, return clean Markdown text"""
    resp = httpx.post(
        FETCH_URL,
        headers=HEADERS,
        json={"url": url, "return_format": "markdown"},
        timeout=45,
    )
    resp.raise_for_status()
    return resp.json().get("content", "")
