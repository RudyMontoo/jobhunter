"""
agent/config_loader.py
Loads and validates config.yaml, with env var overrides.
"""

import os
import yaml
from pathlib import Path


def load_config(config_path: str = "config/config.yaml") -> dict:
    """Load YAML config and override with environment variables if set."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(path) as f:
        config = yaml.safe_load(f)

    # Environment variable overrides (useful for VPS / CI deployments)
    env_overrides = {
        "tinyfish_api_key":    "TINYFISH_API_KEY",
        "openrouter_api_key":  "OPENROUTER_API_KEY",
        "telegram_bot_token":  "TELEGRAM_BOT_TOKEN",
        "telegram_chat_id":    "TELEGRAM_CHAT_ID",
    }
    for config_key, env_key in env_overrides.items():
        env_val = os.getenv(env_key)
        if env_val:
            config[config_key] = env_val

    return config


def validate_config(config: dict) -> list[str]:
    """Return list of warnings for missing/placeholder config values."""
    warnings = []
    placeholders = {
        "tinyfish_api_key": "YOUR_TINYFISH_API_KEY",
        "openrouter_api_key": "YOUR_OPENROUTER_API_KEY",
        "telegram_bot_token": "YOUR_TELEGRAM_BOT_TOKEN",
        "telegram_chat_id": "YOUR_TELEGRAM_CHAT_ID",
    }
    for key, placeholder in placeholders.items():
        val = config.get(key, "")
        if not val or val == placeholder:
            warnings.append(f"⚠ {key} is not set")
    return warnings
