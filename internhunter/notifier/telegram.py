"""notifier/telegram.py — send daily digest + handle 'apply to #N' commands"""
import httpx
import yaml
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

with open(Path(__file__).parent.parent / "config/config.yaml") as f:
    CFG = yaml.safe_load(f)

TOKEN   = CFG["telegram_bot_token"]
CHAT_ID = CFG["telegram_chat_id"]
BASE_URL = f"https://api.telegram.org/bot{TOKEN}"

# In-memory store of today's top roles for apply command lookup
_today_roles: list[dict] = []


def _post(method: str, payload: dict) -> dict:
    resp = httpx.post(f"{BASE_URL}/{method}", json=payload, timeout=20)
    resp.raise_for_status()
    return resp.json()


def send_message(text: str, parse_mode: str = "Markdown") -> None:
    _post("sendMessage", {
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    })


def send_document(file_path: str, caption: str = "") -> None:
    with open(file_path, "rb") as f:
        resp = httpx.post(
            f"{BASE_URL}/sendDocument",
            data={"chat_id": CHAT_ID, "caption": caption},
            files={"document": f},
            timeout=60,
        )
        resp.raise_for_status()


def send_daily_digest(roles: list[dict]) -> None:
    """Send top roles as numbered Telegram messages with apply instructions."""
    global _today_roles
    _today_roles = roles

    if not roles:
        send_message("🔍 *InternHunter* — No new internships above your score threshold today.")
        return

    header = f"🎯 *InternHunter Daily Digest*\n{len(roles)} top matches for you today:\n"
    send_message(header)

    source_icons = {
        "internshala": "🟠",
        "linkedin": "🔵",
        "unstop": "🟣",
        "angellist": "⚫",
    }

    for i, role in enumerate(roles, 1):
        icon = source_icons.get(role.get("source", ""), "🔗")
        msg = (
            f"{icon} *#{i} — {role.get('title')}*\n"
            f"🏢 {role.get('company')} | 📍 {role.get('location')}\n"
            f"💰 {role.get('stipend')} | ⏱ {role.get('duration')}\n"
            f"⭐ *Score: {role.get('score', 0)}/100*\n"
            f"💡 _{role.get('highlight', '')}_\n"
            f"🛠 {', '.join(role.get('matched_skills', []))}\n"
            f"🔗 [Apply Here]({role.get('apply_url', '')})\n"
            f"\nReply `apply {i}` to get tailored CV + cover letter."
        )
        send_message(msg)

    send_message(
        "📌 *Commands:*\n"
        "`apply N` — tailor CV for role #N and send docs\n"
        "`scan now` — trigger immediate scan\n"
        "`status` — resend today's list\n"
        "`help` — show all commands"
    )


def get_updates(offset: int = 0) -> list[dict]:
    result = _post("getUpdates", {"offset": offset, "timeout": 10})
    return result.get("result", [])


def get_today_roles() -> list[dict]:
    return _today_roles


def set_today_roles(roles: list[dict]) -> None:
    global _today_roles
    _today_roles = roles
