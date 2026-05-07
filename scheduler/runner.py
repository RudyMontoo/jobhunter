"""
scheduler/runner.py
Daily scheduler for internship scans + Telegram command/button handler.
Scans at 9 AM, 2 PM, 8 PM IST.
Handles text commands AND inline button taps.
Sends daily health-check ping and error alerts.
"""

import threading
import time
import re
from datetime import datetime
import pytz
import schedule

from agent.scanner import run_daily_scan, notify_top_roles
from agent.drafter import draft_application, notify_draft_ready, sanitize_company_name
from agent.scanner import load_resume
from notifier.telegram import TelegramNotifier
from agent.interview import start_interview, handle_interview_message, end_interview

# ── In-memory store for today's scan results ──────────────────────────────
_today_roles: dict[int, dict] = {}
_roles_lock = threading.Lock()

# Track active interview session (company_name)
_active_interview = None

def _preload_roles():
    """Load roles from last scan if available."""
    global _today_roles
    import json
    from pathlib import Path
    path = Path("output/.last_scan.json")
    if path.exists():
        try:
            with open(path) as f:
                data = json.load(f)
                with _roles_lock:
                    _today_roles = {int(k): v for k, v in data.items()}
            print(f"[Scheduler] Preloaded {len(_today_roles)} roles from last scan.")
        except Exception as e:
            print(f"[Scheduler] Failed to preload roles: {e}")


# ── Scan runner ───────────────────────────────────────────────────────────
def _run_scan(config: dict):
    """Execute a scan and store results. Sends error alert on crash."""
    global _today_roles
    notifier = TelegramNotifier(config)
    try:
        top_roles = run_daily_scan(config)
        with _roles_lock:
            _today_roles = {i + 1: role for i, role in enumerate(top_roles)}
        notify_top_roles(top_roles, config)
    except Exception as e:
        err = f"⚠️ *Scan crashed!*\n```{str(e)[:400]}```"
        print(f"[Scheduler] ERROR: {e}")
        notifier.send(err)


# ── Draft helper ──────────────────────────────────────────────────────────
def _draft_for_role(role_num: int, config: dict):
    """Draft application for role #N and deliver via Telegram."""
    notifier = TelegramNotifier(config)
    with _roles_lock:
        role = _today_roles.get(role_num)

    if not role:
        notifier.send(
            f"⚠ No role *#{role_num}* in the last scan.\n"
            "Run `scan now` first or check the number."
        )
        return

    notifier.send(f"⏳ Drafting application for *#{role_num}*... I'll send everything here shortly.")
    try:
        resume = load_resume()
        result = draft_application(role, resume, config)
        notify_draft_ready(result, config)
    except Exception as e:
        notifier.send(f"⚠️ *Draft failed:*\n```{str(e)[:400]}```")


# ── Text command handler ───────────────────────────────────────────────────
def _handle_text(text: str, config: dict):
    """Parse and handle incoming Telegram text commands."""
    global _active_interview
    text_lower = text.strip().lower()
    notifier   = TelegramNotifier(config)

    # Check if in interview mode
    if _active_interview:
        if text_lower in ["stop", "exit", "quit", "end"]:
            end_interview(_active_interview)
            _active_interview = None
            notifier.send("🛑 Interview practice session ended. Great job!")
            return
            
        # Route to interview module
        response = handle_interview_message(_active_interview, text, config)
        notifier.send(response)
        return

    # "apply to #N" or "apply 2"
    match = re.match(r"apply\s+(?:to\s+)?#?(\d+)", text_lower)
    if match:
        threading.Thread(
            target=_draft_for_role,
            args=(int(match.group(1)), config),
            daemon=True,
        ).start()
        return

    # "scan now"
    if "scan now" in text_lower or text_lower == "scan":
        notifier.send("🔍 Starting manual scan now...")
        threading.Thread(target=_run_scan, args=(config,), daemon=True).start()
        return

    # "status" / "today"
    if "status" in text_lower or "today" in text_lower:
        with _roles_lock:
            roles = list(_today_roles.values())
        if not roles:
            notifier.send("No scan results yet. Send `scan now` to kick one off!")
        else:
            notify_top_roles(roles, config)
        return

    # "help"
    if "help" in text_lower:
        notifier.send(
            "🤖 *JobHunter Commands*\n\n"
            "Tap the *\\[Apply\\]* buttons on any job card — that's all you need!\n\n"
            "_Or type:_\n"
            "`apply to #N` — Draft CV + cover letter for role #N\n"
            "`scan now`    — Trigger an immediate scan\n"
            "`status`      — Resend today's top roles\n"
            "`help`        — Show this message"
        )
        return


# ── Button tap handler ────────────────────────────────────────────────────
def _handle_button(callback_data: str, cq_id: str, config: dict):
    """Handle inline keyboard button taps."""
    global _active_interview
    notifier = TelegramNotifier(config)
    
    # "apply_N" → draft for role N
    match = re.match(r"apply_(\d+)", callback_data)
    if match:
        role_num = int(match.group(1))
        threading.Thread(
            target=_draft_for_role,
            args=(role_num, config),
            daemon=True,
        ).start()
        return
        
    # "practice_company" → start interview
    if callback_data.startswith("practice_"):
        safe_company = callback_data[len("practice_"):]
        # Find the role matching this company
        role = None
        with _roles_lock:
            for r in _today_roles.values():
                if sanitize_company_name(r.get("company", "")) == safe_company:
                    role = r
                    break
                    
        if not role:
            notifier.send("⚠️ Could not find role info for interview practice.")
            return
            
        notifier.send(f"🎤 Starting mock interview for *{role.get('company')}*...\n_(Type 'stop' anytime to end)_")
        _active_interview = safe_company
        
        # Start in background
        def _start_bg():
            resume = load_resume()
            response = start_interview(safe_company, role, resume, config)
            notifier.send(response)
            
        threading.Thread(target=_start_bg, daemon=True).start()
        return

    # "autofill_company" → launch playwright autofill
    if callback_data.startswith("autofill_"):
        safe_company = callback_data[len("autofill_"):]
        notifier.send(f"⚡ Launching autofill browser on your local machine for {safe_company}...")
        import subprocess
        # We run it as a detached process so it doesn't block the agent
        subprocess.Popen(["python3", "-m", "agent.autofill", safe_company])
        return

    # "skip_N" → acknowledge silently
    if callback_data.startswith("skip_"):
        pass  # already answered in poll_commands


# ── Health check ─────────────────────────────────────────────────────────
def _send_health_ping(config: dict):
    """Send a daily 'agent alive' ping so you know it's running."""
    notifier = TelegramNotifier(config)
    ist = pytz.timezone("Asia/Kolkata")
    now = datetime.now(ist).strftime("%Y-%m-%d %H:%M IST")
    with _roles_lock:
        role_count = len(_today_roles)
    notifier.send(
        f"💚 *JobHunter is alive*\n"
        f"Time: {now}\n"
        f"Today's roles in memory: {role_count}\n"
        f"Next scans: 9 AM · 2 PM · 8 PM IST"
    )


# ── Main entry point ──────────────────────────────────────────────────────
def start_scheduler(config: dict):
    """
    - Schedule internship scans at 9 AM, 2 PM, 8 PM IST
    - Schedule daily health ping at 8 AM IST
    - Poll Telegram for text commands AND button taps
    """
    tz_name    = config.get("scan_timezone", "Asia/Kolkata")
    scan_times = ["09:00", "14:00", "20:00"]
    
    _preload_roles()

    for t in scan_times:
        schedule.every().day.at(t).do(_run_scan, config=config)
        print(f"[Scheduler] Scan scheduled at {t} {tz_name}")

    # Daily health ping at 8:00 AM
    schedule.every().day.at("08:00").do(_send_health_ping, config=config)
    print(f"[Scheduler] Health ping scheduled at 08:00 {tz_name}")
    print(f"[Scheduler] LLM model:   {config.get('llm_model')}")
    print(f"[Scheduler] Top N roles: {config.get('top_n_results', 8)}")

    # Telegram polling — both text and button taps
    notifier = TelegramNotifier(config)
    telegram_thread = threading.Thread(
        target=notifier.poll_commands,
        kwargs={
            "text_callback":   lambda text:           _handle_text(text, config),
            "button_callback": lambda data, cq_id:    _handle_button(data, cq_id, config),
        },
        daemon=True,
    )
    telegram_thread.start()

    # Startup notification
    notifier.send(
        "🚀 *JobHunter Internship Agent started!*\n"
        "Scanning at *9 AM · 2 PM · 8 PM IST* daily.\n\n"
        "Tap *\\[Apply\\]* on any job card to get your tailored CV instantly.\n"
        "Or send `scan now` to kick off a scan right now!"
    )

    print("[Scheduler] Agent running. Press Ctrl+C to stop.\n")
    while True:
        schedule.run_pending()
        time.sleep(30)
