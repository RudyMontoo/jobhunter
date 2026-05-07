"""
tools/llm.py
OpenRouter LLM wrapper for all agent reasoning tasks.
"""

import httpx
import os
import json
from typing import Optional


OPENROUTER_BASE = "https://openrouter.ai/api/v1/chat/completions"


def _get_api_key(config: dict) -> str:
    key = config.get("openrouter_api_key") or os.getenv("OPENROUTER_API_KEY", "")
    if not key or key == "YOUR_OPENROUTER_API_KEY":
        raise ValueError("OpenRouter API key not set. Update config/config.yaml or set OPENROUTER_API_KEY env var.")
    return key


def chat(
    system_prompt: str,
    user_message: str,
    config: dict,
    temperature: float = 0.3,
    max_tokens: int = 4096,
) -> Optional[str]:
    """
    Single-turn LLM call via OpenRouter.
    Returns the assistant's reply as a string.
    """
    api_key = _get_api_key(config)
    model = config.get("llm_model", "deepseek/deepseek-chat-v3-0324:free")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/RudyMontoo/jobhunter",
        "X-Title": "JobHunter Agent",
    }
    payload = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_message},
        ],
    }

    # Retry up to 3 times with exponential backoff on 429
    import time
    for attempt in range(3):
        try:
            resp = httpx.post(OPENROUTER_BASE, json=payload, headers=headers, timeout=120)
            if resp.status_code == 429:
                wait = 10 * (attempt + 1)
                print(f"[LLM] Rate limited (429). Retrying in {wait}s... (attempt {attempt+1}/3)")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except httpx.HTTPStatusError as e:
            print(f"[LLM] HTTP error {e.response.status_code}: {e.response.text[:200]}")
            return None
        except (KeyError, IndexError) as e:
            print(f"[LLM] Unexpected response format: {e}")
            return None
        except Exception as e:
            print(f"[LLM] Error: {e}")
            return None
    print("[LLM] Max retries reached. Skipping this call.")
    return None


def chat_json(
    system_prompt: str,
    user_message: str,
    config: dict,
    temperature: float = 0.2,
) -> Optional[dict | list]:
    """
    LLM call that expects and parses a JSON response.
    Strips markdown fences if present.
    """
    system_with_json = system_prompt + "\n\nRespond ONLY with valid JSON. No preamble, no markdown fences."
    raw = chat(system_with_json, user_message, config, temperature=temperature)
    if not raw:
        return None
    # Strip possible ```json fences
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        cleaned = "\n".join(lines[1:-1]) if lines[-1] == "```" else "\n".join(lines[1:])
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        print(f"[LLM] JSON parse error: {e}\nRaw: {raw[:300]}")
        return None
