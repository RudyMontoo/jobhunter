"""
notifier/telegram.py
Send messages, inline keyboard cards, and receive commands via Telegram Bot API.
Supports:
  - Plain text messages
  - Messages with inline keyboard buttons (send_with_buttons)
  - Callback query polling (button taps)
  - Long-poll for text commands
"""

import httpx
import os
import time
from typing import Optional, Callable


class TelegramNotifier:
    def __init__(self, config: dict):
        self.token   = config.get("telegram_bot_token") or os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = config.get("telegram_chat_id")   or os.getenv("TELEGRAM_CHAT_ID", "")
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self._last_update_id = 0

    def _is_configured(self) -> bool:
        return bool(
            self.token   and self.token   != "YOUR_TELEGRAM_BOT_TOKEN"
            and self.chat_id and self.chat_id != "YOUR_TELEGRAM_CHAT_ID"
        )

    # ── Send plain text ───────────────────────────────────────────────────
    def send(self, message: str, parse_mode: str = "Markdown") -> bool:
        """Send a plain text message to the configured chat."""
        if not self._is_configured():
            print(f"[Telegram] Not configured — console output:\n{message}")
            return False
        try:
            resp = httpx.post(
                f"{self.base_url}/sendMessage",
                json={
                    "chat_id":                  self.chat_id,
                    "text":                     message,
                    "parse_mode":               parse_mode,
                    "disable_web_page_preview": True,
                },
                timeout=15,
            )
            resp.raise_for_status()
            return True
        except Exception as e:
            print(f"[Telegram] Send error: {e}")
            return False

    # ── Send with inline keyboard buttons ────────────────────────────────
    def send_with_buttons(
        self,
        message: str,
        buttons: list[list[dict]],
        parse_mode: str = "Markdown",
    ) -> bool:
        """
        Send a message with an inline keyboard.

        buttons format — list of rows, each row is a list of button dicts:
          [
            [{"text": "🚀 Apply to #1", "callback_data": "apply_1"},
             {"text": "🔗 Open JD",    "url": "https://..."}],
          ]
        """
        if not self._is_configured():
            print(f"[Telegram] Not configured — console output:\n{message}")
            return False
        try:
            resp = httpx.post(
                f"{self.base_url}/sendMessage",
                json={
                    "chat_id":                  self.chat_id,
                    "text":                     message,
                    "parse_mode":               parse_mode,
                    "disable_web_page_preview": True,
                    "reply_markup": {
                        "inline_keyboard": buttons
                    },
                },
                timeout=15,
            )
            resp.raise_for_status()
            return True
        except Exception as e:
            print(f"[Telegram] Send-with-buttons error: {e}")
            return False

    # ── Answer a callback query (acknowledge button tap) ─────────────────
    def answer_callback(self, callback_query_id: str, text: str = "") -> None:
        """Dismiss the loading spinner after a button tap."""
        try:
            httpx.post(
                f"{self.base_url}/answerCallbackQuery",
                json={"callback_query_id": callback_query_id, "text": text},
                timeout=10,
            )
        except Exception as e:
            print(f"[Telegram] answerCallbackQuery error: {e}")

    # ── Long-poll for both text commands AND button taps ─────────────────
    def poll_commands(
        self,
        text_callback:   Callable[[str], None],
        button_callback: Callable[[str, str], None] | None = None,
        poll_interval:   int = 5,
    ):
        """
        Long-poll for incoming updates.

        text_callback(text)                    — called for every text message
        button_callback(callback_data, cq_id)  — called when a button is tapped
        """
        if not self._is_configured():
            print("[Telegram] Not configured — command polling disabled.")
            return

        print("[Telegram] Polling for messages and button taps...")
        while True:
            try:
                resp = httpx.get(
                    f"{self.base_url}/getUpdates",
                    params={"offset": self._last_update_id + 1, "timeout": 30},
                    timeout=35,
                )
                data = resp.json()
                for update in data.get("result", []):
                    self._last_update_id = update["update_id"]

                    # ── Text message ──
                    msg = update.get("message", {})
                    text = msg.get("text", "")
                    if text:
                        print(f"[Telegram] Text: {text}")
                        text_callback(text)

                    # ── Button tap (callback_query) ──
                    cq = update.get("callback_query")
                    if cq:
                        cq_data = cq.get("data", "")
                        cq_id   = cq.get("id", "")
                        print(f"[Telegram] Button tap: {cq_data}")
                        self.answer_callback(cq_id, "⏳ Processing...")
                        if button_callback:
                            button_callback(cq_data, cq_id)

            except Exception as e:
                print(f"[Telegram] Poll error: {e}")
            time.sleep(poll_interval)
