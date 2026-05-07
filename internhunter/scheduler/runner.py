"""scheduler/runner.py — daily cron + Telegram command loop"""
import schedule
import time
import logging
import threading
import yaml
from pathlib import Path
from datetime import datetime
import pytz

logger = logging.getLogger(__name__)

with open(Path(__file__).parent.parent / "config/config.yaml") as f:
    CFG = yaml.safe_load(f)

SCAN_TIME = CFG.get("scan_time", "09:00")
TZ_NAME   = CFG.get("scan_timezone", "Asia/Kolkata")
TZ        = pytz.timezone(TZ_NAME)

_update_offset = 0


def run_full_scan():
    """Full pipeline: scan → score → notify."""
    from agent.scanner import scan_all
    from agent.scorer  import score_and_rank
    from notifier.telegram import send_daily_digest, set_today_roles, send_message

    logger.info("=== Starting full scan ===")
    send_message("⏳ *InternHunter* — Scan started, give me a few minutes...")

    try:
        raw_roles = scan_all()
        top_roles = score_and_rank(raw_roles)
        set_today_roles(top_roles)
        send_daily_digest(top_roles)
        logger.info(f"Scan complete. Sent {len(top_roles)} roles.")
    except Exception as e:
        logger.error(f"Scan failed: {e}", exc_info=True)
        send_message(f"❌ *Scan failed:* `{e}`")


def handle_apply(role_num: int):
    """Tailor CV for role #N and send docs via Telegram."""
    from agent.tailor import tailor_for_role
    from notifier.telegram import get_today_roles, send_message, send_document

    roles = get_today_roles()
    if not roles:
        send_message("❌ No roles loaded. Run `scan now` first.")
        return
    if role_num < 1 or role_num > len(roles):
        send_message(f"❌ Invalid role number. Choose between 1 and {len(roles)}.")
        return

    role = roles[role_num - 1]
    send_message(f"✍️ Tailoring CV for *{role.get('title')}* at *{role.get('company')}*...")

    try:
        paths = tailor_for_role(role)
        send_message(
            f"✅ *Done! Documents ready for #{role_num}:*\n"
            f"🏢 {role.get('company')} — {role.get('title')}\n"
            f"🔗 [Apply Here]({role.get('apply_url', '')})"
        )
        # Send resume MD
        send_document(paths["resume_md"], caption=f"📄 Tailored Resume — {role.get('company')}")
        send_document(paths["cover_md"],  caption=f"✉️ Cover Letter — {role.get('company')}")
        # Send PDFs if generated
        if paths.get("resume_pdf"):
            send_document(paths["resume_pdf"], caption=f"📄 Resume PDF — {role.get('company')}")
        if paths.get("cover_pdf"):
            send_document(paths["cover_pdf"], caption=f"✉️ Cover Letter PDF — {role.get('company')}")
    except Exception as e:
        logger.error(f"Tailor failed: {e}", exc_info=True)
        send_message(f"❌ Tailoring failed: `{e}`")


def poll_telegram():
    """Poll Telegram for incoming commands."""
    global _update_offset
    from notifier.telegram import get_updates, send_message, send_daily_digest, get_today_roles

    while True:
        try:
            updates = get_updates(offset=_update_offset)
            for update in updates:
                _update_offset = update["update_id"] + 1
                msg = update.get("message", {})
                text = msg.get("text", "").strip().lower()

                if text.startswith("apply "):
                    parts = text.split()
                    if len(parts) == 2 and parts[1].isdigit():
                        threading.Thread(
                            target=handle_apply, args=(int(parts[1]),), daemon=True
                        ).start()
                    else:
                        send_message("Usage: `apply N` (e.g. `apply 2`)")

                elif text in ("scan now", "scan"):
                    threading.Thread(target=run_full_scan, daemon=True).start()

                elif text in ("status", "today"):
                    roles = get_today_roles()
                    if roles:
                        from notifier.telegram import send_daily_digest
                        send_daily_digest(roles)
                    else:
                        send_message("No scan run yet today. Try `scan now`.")

                elif text == "help":
                    send_message(
                        "🤖 *InternHunter Commands:*\n"
                        "`apply N` — tailor CV for role #N\n"
                        "`scan now` — immediate scan\n"
                        "`status` — resend today's top roles\n"
                        "`help` — this message"
                    )
        except Exception as e:
            logger.warning(f"Telegram poll error: {e}")

        time.sleep(3)


def start():
    """Start the scheduler and Telegram command listener."""
    from notifier.telegram import send_message

    logger.info(f"InternHunter starting — daily scan at {SCAN_TIME} {TZ_NAME}")
    send_message(f"🟢 *InternHunter is online!*\nDaily scan scheduled at `{SCAN_TIME} IST`.\nSend `scan now` to run immediately.")

    # Schedule daily scan
    schedule.every().day.at(SCAN_TIME).do(run_full_scan)

    # Start Telegram listener in background thread
    telegram_thread = threading.Thread(target=poll_telegram, daemon=True)
    telegram_thread.start()

    # Main scheduler loop
    while True:
        schedule.run_pending()
        time.sleep(30)
