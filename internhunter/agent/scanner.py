"""agent/scanner.py — scrapes Internshala, LinkedIn, Unstop, AngelList"""
import yaml
import logging
from pathlib import Path
from tools import tinyfish, llm

logger = logging.getLogger(__name__)

with open(Path(__file__).parent.parent / "config/config.yaml") as f:
    CFG = yaml.safe_load(f)

INTERESTS  = CFG.get("interests", [])
BLACKLIST  = [b.lower() for b in CFG.get("blacklist", [])]
MIN_STIPEND = CFG.get("min_stipend_inr", 0)

# Search queries per platform — tailored to Rudra's interests
PLATFORM_QUERIES = {
    "internshala": [
        "site:internshala.com internship machine learning Python 2026",
        "site:internshala.com internship embedded systems IoT 2026",
        "site:internshala.com internship Flutter React Native 2026",
    ],
    "linkedin": [
        "site:linkedin.com/jobs internship ML computer vision India 2026",
        "site:linkedin.com/jobs internship full stack React Python India 2026",
        "site:linkedin.com/jobs internship embedded firmware ESP32 India 2026",
    ],
    "unstop": [
        "site:unstop.com internship machine learning India 2026",
        "site:unstop.com internship software developer India 2026",
    ],
    "angellist": [
        "site:wellfound.com internship machine learning India 2026",
        "site:wellfound.com internship software engineer India startup 2026",
    ],
}

with open(Path(__file__).parent.parent / "prompts/prompt_a_scanner.txt") as f:
    SCANNER_PROMPT = f.read()


def _is_blacklisted(role: dict) -> bool:
    text = (role.get("title", "") + " " + role.get("description_snippet", "")).lower()
    return any(b in text for b in BLACKLIST)


def _parse_stipend_inr(stipend_str: str) -> int:
    """Extract numeric stipend value from string."""
    import re
    nums = re.findall(r"\d[\d,]*", stipend_str.replace(",", ""))
    if not nums:
        return 0
    return int(nums[0])


def scan_all() -> list[dict]:
    """Scrape all platforms, extract roles, return deduplicated list."""
    all_roles = []
    seen_titles = set()

    for platform, queries in PLATFORM_QUERIES.items():
        logger.info(f"Scanning {platform}...")
        for query in queries:
            try:
                results = tinyfish.search(query, max_results=5)
                for result in results:
                    try:
                        page_md = tinyfish.fetch(result["url"])
                        if not page_md or len(page_md) < 200:
                            continue
                        extracted = llm.chat_json(
                            system=SCANNER_PROMPT,
                            user=f"Source platform: {platform}\nURL: {result['url']}\n\n{page_md[:6000]}"
                        )
                        roles = extracted.get("roles", [])
                        for role in roles:
                            role["source"] = platform
                            key = f"{role.get('title','')}|{role.get('company','')}"
                            if key not in seen_titles and not _is_blacklisted(role):
                                # stipend filter
                                stipend_val = _parse_stipend_inr(role.get("stipend", ""))
                                if MIN_STIPEND == 0 or stipend_val == 0 or stipend_val >= MIN_STIPEND:
                                    seen_titles.add(key)
                                    all_roles.append(role)
                    except Exception as e:
                        logger.warning(f"Fetch/parse error for {result.get('url')}: {e}")
            except Exception as e:
                logger.warning(f"Search error [{platform}|{query}]: {e}")

    logger.info(f"Scanner found {len(all_roles)} raw roles across all platforms")
    return all_roles
