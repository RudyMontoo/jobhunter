"""agent/scorer.py — scores each role against resume + interests"""
import yaml
import logging
from pathlib import Path
from tools import llm

logger = logging.getLogger(__name__)

BASE = Path(__file__).parent.parent
with open(BASE / "config/config.yaml") as f:
    CFG = yaml.safe_load(f)

with open(BASE / "config/resume.txt") as f:
    RESUME = f.read()

with open(BASE / "prompts/prompt_b_scorer.txt") as f:
    SCORER_PROMPT = f.read()

MIN_SCORE = CFG.get("min_score_to_notify", 70)
MAX_RESULTS = CFG.get("max_results_per_scan", 5)


def score_role(role: dict) -> dict:
    """Score a single role. Returns role dict with score fields added."""
    role_text = f"""
Title: {role.get('title')}
Company: {role.get('company')}
Location: {role.get('location')}
Stipend: {role.get('stipend')}
Duration: {role.get('duration')}
Skills required: {', '.join(role.get('skills_required', []))}
Description: {role.get('description_snippet')}
""".strip()

    try:
        result = llm.chat_json(
            system=SCORER_PROMPT,
            user=f"RESUME:\n{RESUME}\n\nINTERNSHIP ROLE:\n{role_text}"
        )
        role.update(result)
    except Exception as e:
        logger.warning(f"Scoring failed for {role.get('title')}: {e}")
        role["score"] = 0
        role["fit_summary"] = "Scoring failed"
        role["highlight"] = ""
        role["matched_skills"] = []
        role["missing_skills"] = []

    return role


def score_and_rank(roles: list[dict]) -> list[dict]:
    """Score all roles, filter by min score, return top N sorted."""
    logger.info(f"Scoring {len(roles)} roles...")
    scored = [score_role(r) for r in roles]
    qualified = [r for r in scored if r.get("score", 0) >= MIN_SCORE]
    ranked = sorted(qualified, key=lambda r: r.get("score", 0), reverse=True)
    top = ranked[:MAX_RESULTS]
    logger.info(f"{len(qualified)} qualified (score>={MIN_SCORE}), returning top {len(top)}")
    return top
