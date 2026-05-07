"""tools/llm.py — OpenRouter LLM wrapper with JSON mode"""
import httpx
import json
import yaml
from pathlib import Path

with open(Path(__file__).parent.parent / "config/config.yaml") as f:
    CFG = yaml.safe_load(f)

API_KEY = CFG["openrouter_api_key"]
MODEL   = CFG.get("llm_model", "meta-llama/llama-3.3-70b-instruct:free")
URL     = "https://openrouter.ai/api/v1/chat/completions"
HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
    "HTTP-Referer": "https://github.com/RudyMontoo/internhunter",
}


def chat(system: str, user: str, json_mode: bool = False, max_tokens: int = 2048) -> str:
    payload = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user",   "content": user},
        ],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    resp = httpx.post(URL, headers=HEADERS, json=payload, timeout=90)
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def chat_json(system: str, user: str) -> dict:
    raw = chat(system, user, json_mode=True)
    raw = raw.strip().lstrip("```json").rstrip("```").strip()
    return json.loads(raw)
