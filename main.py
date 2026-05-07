#!/usr/bin/env python3
"""
main.py — JobHunter Agent entry point

Usage:
  python main.py              # Start scheduler (daily scan + Telegram commands)
  python main.py --scan-now   # Run a scan immediately and exit
  python main.py --draft 2    # Draft application for role #2 from last scan
  python main.py --check      # Validate config and API keys
"""

import sys
import argparse
from agent.config_loader import load_config, validate_config


def cmd_start(config: dict):
    """Start the full scheduler + Telegram listener."""
    from scheduler.runner import start_scheduler
    start_scheduler(config)


def cmd_scan_now(config: dict):
    """Run a one-off scan immediately."""
    from agent.scanner import run_daily_scan, notify_top_roles
    top_roles = run_daily_scan(config)
    notify_top_roles(top_roles, config)
    print(f"\n[Main] Scan complete. {len(top_roles)} roles found.")


def cmd_draft(config: dict, role_num: int):
    """Draft application for a specific role number (from last scan)."""
    import json
    from pathlib import Path
    from agent.drafter import draft_application, notify_draft_ready
    from agent.scanner import load_resume

    # Try to load last scan results
    last_scan_path = Path("output/.last_scan.json")
    if not last_scan_path.exists():
        print("[Main] No previous scan results found. Run --scan-now first.")
        sys.exit(1)

    with open(last_scan_path) as f:
        roles = json.load(f)

    role = roles.get(str(role_num))
    if not role:
        print(f"[Main] Role #{role_num} not found in last scan.")
        sys.exit(1)

    resume = load_resume()
    result = draft_application(role, resume, config)
    notify_draft_ready(result, config)
    print(f"\n[Main] Draft complete: {result['output_dir']}")


def cmd_check(config: dict):
    """Validate config and print status."""
    warnings = validate_config(config)
    if warnings:
        print("Config warnings:")
        for w in warnings:
            print(f"  {w}")
    else:
        print("✅ All API keys configured.")

    print(f"\nConfig summary:")
    print(f"  LLM model:    {config.get('llm_model')}")
    print(f"  Scan time:    {config.get('scan_time')} {config.get('scan_timezone')}")
    print(f"  Top N roles:  {config.get('top_n_results')}")
    print(f"  Output dir:   {config.get('output_dir')}")

    from pathlib import Path
    companies_path = Path("config/companies.txt")
    if companies_path.exists():
        companies = [l.strip() for l in companies_path.read_text().splitlines()
                     if l.strip() and not l.strip().startswith("#")]
        print(f"  Companies:    {len(companies)} targets loaded")
    else:
        print("  Companies:    ⚠ config/companies.txt not found")


def main():
    parser = argparse.ArgumentParser(description="JobHunter — AI-powered job search agent")
    parser.add_argument("--scan-now",  action="store_true", help="Run scan immediately")
    parser.add_argument("--draft",     type=int, metavar="N", help="Draft application for role #N")
    parser.add_argument("--check",     action="store_true", help="Validate config")
    parser.add_argument("--config",    default="config/config.yaml", help="Path to config file")
    args = parser.parse_args()

    try:
        config = load_config(args.config)
    except FileNotFoundError as e:
        print(f"[Main] Error: {e}")
        sys.exit(1)

    # Show warnings but don't block
    warnings = validate_config(config)
    for w in warnings:
        print(w)

    if args.check:
        cmd_check(config)
    elif args.scan_now:
        cmd_scan_now(config)
    elif args.draft:
        cmd_draft(config, args.draft)
    else:
        cmd_start(config)


if __name__ == "__main__":
    main()
