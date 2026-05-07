#!/usr/bin/env python3
"""main.py — InternHunter Pro entry point"""
import sys
import logging
import yaml
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/agent.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("main")

Path("logs").mkdir(exist_ok=True)
Path("output").mkdir(exist_ok=True)


def check_config():
    """Validate all keys and files are in place."""
    with open("config/config.yaml") as f:
        cfg = yaml.safe_load(f)

    errors = []
    for key in ["tinyfish_api_key", "openrouter_api_key", "telegram_bot_token", "telegram_chat_id"]:
        val = cfg.get(key, "")
        if not val or "your" in val.lower():
            errors.append(f"  ✗ {key} — not set")
        else:
            print(f"  ✓ {key} — OK")

    companies_file = Path("config/companies.txt")
    print(f"  ✓ config/resume.txt — {'exists' if Path('config/resume.txt').exists() else 'MISSING'}")

    if errors:
        print("\n❌ Config errors found:")
        for e in errors:
            print(e)
        sys.exit(1)
    else:
        print("\n✅ All config valid. Ready to run.")


def main():
    args = sys.argv[1:]

    if "--check" in args:
        print("🔍 Checking config...")
        check_config()

    elif "--scan-now" in args:
        logger.info("Manual scan triggered via CLI")
        from agent.scanner import scan_all
        from agent.scorer  import score_and_rank
        from notifier.telegram import send_daily_digest, set_today_roles

        raw   = scan_all()
        top   = score_and_rank(raw)
        set_today_roles(top)
        send_daily_digest(top)
        logger.info("Manual scan complete.")

    elif "--tailor" in args:
        # Usage: python main.py --tailor N
        idx = args.index("--tailor")
        role_num = int(args[idx + 1]) if idx + 1 < len(args) else 1
        from scheduler.runner import handle_apply
        handle_apply(role_num)

    else:
        # Start full 24/7 agent
        from scheduler.runner import start
        start()


if __name__ == "__main__":
    main()
