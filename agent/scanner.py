"""
agent/scanner.py
Search-query-driven internship scanner.

Pipeline:
  1. Load search queries from config/search_queries.txt
  2. TinyFish Search each query → collect individual listing URLs
  3. Deduplicate against already-notified URLs
  4. TinyFish Fetch each listing page → full JD markdown
  5. LLM scores the JD against resume (0–100)
  6. Sort + take top N → notify via Telegram with inline [Apply] buttons
"""

import re
import json
import time
from datetime import datetime
from pathlib import Path

from tools.tinyfish import search, fetch
from tools.llm import chat_json, chat
from notifier.telegram import TelegramNotifier
import re as _re



def _sanitize_url(url: str) -> str:
    """Fix common LLM URL artifacts (e.g. 'httpshttps://', leading junk)."""
    if not url:
        return ""
    # Strip any non-http prefix garbage before the real protocol
    url = _re.sub(r'^[^h]*(https?://)', r'\1', url.strip())
    # Fix doubled protocol e.g. 'httpshttps://' or 'http:https://'
    url = _re.sub(r'^https?:/?/?https?://', 'https://', url)
    url = _re.sub(r'^https?:/?/?http://', 'http://', url)
    return url


# ── Scoring prompt — tuned for fresher/internship context ─────────────────
SCORE_SYSTEM_PROMPT = """You are a job-match scoring assistant specialising in
FRESHER and INTERNSHIP roles for early-career candidates (0–1 year experience).

Given a candidate's resume and a job/internship description, score on:
- stack_overlap  (0–40): How many of the JD's required technologies does the
                         candidate actually have? Partial credit for adjacent skills.
- fresher_fit    (0–30): Is this role open to freshers / interns / new grads?
                         High score = explicitly for freshers or interns.
                         Low score = requires 3+ years experience.
- project_impact (0–20): Do the candidate's projects demonstrate the kind of
                         work this role requires?
- company_quality (0–10): Is this a reputable company / well-funded startup?

Return ONLY a valid JSON object (no markdown, no preamble):
{
  "stack_overlap":   <int 0-40>,
  "fresher_fit":     <int 0-30>,
  "project_impact":  <int 0-20>,
  "company_quality": <int 0-10>,
  "total_score":     <int 0-100>,
  "why_it_fits":     "<one-line specific reason this role fits the candidate>",
  "title":           "<job/internship title>",
  "company":         "<company name>",
  "location":        "<location or Remote>",
  "stack":           "<comma-separated key tech from JD>",
  "application_url": "<direct apply URL if found, else the page URL>"
}"""


# ── Seen-URL deduplication ─────────────────────────────────────────────────
SEEN_URLS_PATH = Path("output/.seen_urls.json")


def _load_seen_urls() -> set:
    if SEEN_URLS_PATH.exists():
        try:
            return set(json.loads(SEEN_URLS_PATH.read_text()))
        except Exception:
            return set()
    return set()


def _save_seen_urls(seen: set):
    SEEN_URLS_PATH.parent.mkdir(parents=True, exist_ok=True)
    recent = list(seen)[-500:]
    SEEN_URLS_PATH.write_text(json.dumps(recent, indent=2))


# ── Loaders ───────────────────────────────────────────────────────────────
def load_search_queries(path: str = "config/search_queries.txt") -> list[str]:
    """Load search queries from file, skip comments and blanks."""
    try:
        with open(path) as f:
            return [
                line.strip()
                for line in f
                if line.strip() and not line.strip().startswith("#")
            ]
    except FileNotFoundError:
        print(f"[Scanner] ⚠ {path} not found — falling back to companies.txt")
        return _load_legacy_companies()


def _load_legacy_companies(path: str = "config/companies.txt") -> list[str]:
    """Backward compat: load old company URL list as single-URL 'queries'."""
    try:
        with open(path) as f:
            return [
                line.strip()
                for line in f
                if line.strip() and not line.strip().startswith("#")
            ]
    except FileNotFoundError:
        return []


def load_resume(path: str = "config/resume.txt") -> str:
    try:
        with open(path) as f:
            return f.read()
    except FileNotFoundError:
        return "No resume found."


# ── Core: score a single role against resume ───────────────────────────────
def score_role(jd_content: str, resume: str, role_url: str, config: dict) -> dict | None:
    user_msg = f"""Candidate Resume:
{resume}

---
Job/Internship Description (from {role_url}):
{jd_content[:6000]}
"""
    result = chat_json(SCORE_SYSTEM_PROMPT, user_msg, config)
    if isinstance(result, dict):
        result["source_url"] = role_url
        return result
    return None


# ── Exclude-keyword filter ─────────────────────────────────────────────────
def _is_excluded(title: str, config: dict) -> bool:
    exclude = [k.lower() for k in config.get("filters", {}).get("exclude_keywords", [])]
    title_lower = title.lower()
    return any(kw in title_lower for kw in exclude)


# ── Main scan pipeline ─────────────────────────────────────────────────────
def run_daily_scan(config: dict) -> list[dict]:
    """
    Search-query-driven scan pipeline:
    1. Load search queries from config/search_queries.txt
    2. TinyFish Search each query → collect candidate URLs
    3. Deduplicate against already-seen URLs
    4. TinyFish Fetch each URL → full JD markdown
    5. LLM score against resume
    6. Return top N ranked roles
    """
    print(f"\n{'='*62}")
    print(f"  InternHunter Scan — {datetime.now().strftime('%Y-%m-%d %H:%M IST')}")
    print(f"{'='*62}\n")

    queries   = load_search_queries()
    resume    = load_resume()
    top_n     = config.get("top_n_results", 8)
    max_per_q = config.get("max_results_per_query", 5)
    seen_urls = _load_seen_urls()

    if not queries:
        print("[Scanner] No search queries found. Add queries to config/search_queries.txt")
        return []

    print(f"[Scanner] Running {len(queries)} search queries (max {max_per_q} results each)...\n")

    # ── Step 1 & 2: Search → collect candidate URLs ──────────────────────
    candidate_urls: list[dict] = []  # [{url, title, snippet, query}]

    for i, query in enumerate(queries):
        if i > 0:
            time.sleep(13)  # TinyFish free tier = 5 RPM → 12s+ between calls
        print(f"[Scanner] Searching: {query[:70]}")
        results = search(query, config, max_results=max_per_q)
        for r in results:
            url = r.get("url", "")
            if url and url not in seen_urls:
                candidate_urls.append({
                    "url":     url,
                    "title":   r.get("title", ""),
                    "snippet": r.get("snippet", ""),
                    "query":   query,
                })
        print(f"[Scanner]   → {len(results)} results")

    # Dedup by URL across all queries
    seen_candidate = set()
    unique_candidates = []
    for c in candidate_urls:
        if c["url"] not in seen_candidate:
            seen_candidate.add(c["url"])
            unique_candidates.append(c)

    skipped = len(candidate_urls) - len(unique_candidates)
    print(f"\n[Scanner] Total unique candidate URLs: {len(unique_candidates)} "
          f"({skipped} cross-query dupes removed)\n")

    if not unique_candidates:
        print("[Scanner] No new listings found this scan.")
        return []

    # ── Step 3: Fetch JD + score each candidate ───────────────────────────
    scored_roles: list[dict] = []
    filters = config.get("filters", {})
    min_score = config.get("min_score", 55)  # only keep roles scoring above this

    for i, candidate in enumerate(unique_candidates):
        url   = candidate["url"]
        title = candidate.get("title", "")

        # Pre-filter by exclude keywords (fast, no API call needed)
        if _is_excluded(title, config):
            print(f"[Scanner] ⏭  Skipped (excluded title): {title[:60]}")
            continue

        print(f"[Scanner] [{i+1}/{len(unique_candidates)}] Scoring: {title[:55]} @ {url[:50]}")
        time.sleep(6)  # space API calls within free-tier limit

        # Fetch the individual listing page (static/SSR — works on all platforms)
        jd_content = fetch(url, config)
        if not jd_content or len(jd_content) < 100:
            # Fall back to snippet from search result
            jd_content = (
                f"Title: {title}\n"
                f"URL: {url}\n"
                f"Snippet: {candidate.get('snippet', '')}"
            )
            print(f"[Scanner]   ⚠ Fetch returned minimal content — using snippet")

        score = score_role(jd_content, resume, url, config)
        if not score:
            continue

        score.setdefault("title", title)
        total = score.get("total_score", 0)

        if total < min_score:
            print(f"[Scanner]   ✗ Score {total}/100 (below threshold {min_score})")
            continue

        print(f"[Scanner]   ✓ Score {total}/100 — {score.get('title')} @ {score.get('company')}")
        scored_roles.append(score)

    # ── Step 4: Sort, take top N, persist ────────────────────────────────
    scored_roles.sort(key=lambda x: x.get("total_score", 0), reverse=True)
    top_roles = scored_roles[:top_n]

    # Mark URLs as seen
    for role in top_roles:
        url = role.get("application_url") or role.get("source_url")
        if url:
            seen_urls.add(url)
    _save_seen_urls(seen_urls)

    # Persist last scan for `--draft N` CLI flag
    last_scan_path = Path("output/.last_scan.json")
    last_scan_path.parent.mkdir(parents=True, exist_ok=True)
    last_scan_path.write_text(
        json.dumps({str(i + 1): role for i, role in enumerate(top_roles)}, indent=2)
    )

    print(f"\n[Scanner] ✅ {len(top_roles)} top roles selected from {len(scored_roles)} scored.")
    return top_roles


# ── Telegram notification ──────────────────────────────────────────────────
def notify_top_roles(top_roles: list[dict], config: dict) -> list[dict]:
    """Send top roles to Telegram — each as a card with an inline Apply button."""
    notifier = TelegramNotifier(config)

    if not top_roles:
        notifier.send(
            "🔍 *Internship Scan Complete*\n\n"
            "No new listings this scan. I'll check again later!"
        )
        return top_roles

    # Header
    notifier.send(
        f"🎯 *InternHunter — {datetime.now().strftime('%b %d %H:%M IST')}*\n"
        f"Found *{len(top_roles)} fresh matches!* Tap Apply to get your tailored CV instantly 👇"
    )

    # One card per role with inline [Apply to #N] button
    for i, role in enumerate(top_roles, 1):
        score     = role.get("total_score", "?")
        apply_url = _sanitize_url(
            role.get("application_url") or role.get("source_url", "")
        )
        # Store sanitized URL back so drafter gets a clean URL too
        if apply_url:
            role["application_url"] = apply_url

        card = (
            f"*#{i}* `{score}/100` | *{role.get('company', 'N/A')}*\n"
            f"💼 {role.get('title', 'N/A')}\n"
            f"📍 {role.get('location', 'N/A')} | 🛠 `{role.get('stack', 'N/A')}`\n"
            f"✅ {role.get('why_it_fits', 'Good match')}\n"
            f"🔗 {apply_url}"
        )

        # Build button row — only include URL button if URL is valid http(s)
        buttons_row = [{"text": f"🚀 Apply to #{i}", "callback_data": f"apply_{i}"}]
        if apply_url and apply_url.startswith(("http://", "https://")):
            buttons_row.append({"text": "🔗 Open JD", "url": apply_url})
        else:
            buttons_row.append({"text": "⏭ Skip", "callback_data": f"skip_{i}"})

        # Try with buttons; fall back to plain send if Telegram rejects it
        ok = notifier.send_with_buttons(card, buttons=[buttons_row])
        if not ok:
            notifier.send(card)

    print(f"\n[Scanner] Telegram cards sent for {len(top_roles)} roles.")
    return top_roles
