"""Loads and merges configuration: environments.yaml + settings.yaml + .env.

Usage:
    from core.config import load_config
    cfg = load_config()
    cfg["ai_base_url"], cfg["auth"]["login_path"], cfg["env"] ...
"""
import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"


def _read_yaml(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@lru_cache(maxsize=1)
def load_config() -> dict:
    """Build a single config dict for the active environment.

    Secrets are pulled from environment variables (.env), never from YAML.
    """
    load_dotenv(ROOT / ".env")

    env_name = os.getenv("YALLE_ENV", "local")
    environments = _read_yaml(CONFIG_DIR / "environments.yaml")
    settings = _read_yaml(CONFIG_DIR / "settings.yaml")

    if env_name not in environments:
        raise ValueError(
            f"Environment '{env_name}' not found in environments.yaml. "
            f"Available: {list(environments)}"
        )

    env_cfg = environments[env_name]

    cfg = {
        "env": env_name,
        "auth_base_url": env_cfg.get("auth_base_url"),
        "api_base_url": env_cfg.get("api_base_url"),
        "web_base_url": env_cfg.get("web_base_url"),
        "db": dict(env_cfg.get("db", {})),
        # API contract / behaviour settings
        "auth": settings.get("auth", {}),
        "api": settings.get("api", {}),
        "ai": settings.get("ai", {}),
        "calendar": settings.get("calendar", {}),
        "web": settings.get("web", {}),
        "timeouts": settings.get("timeouts", {}),
        # Merge DB table settings into the db block
    }
    cfg["db"].update(settings.get("db", {}))

    # Secrets from .env
    cfg["credentials"] = {
        "username": os.getenv("LOGIN_USERNAME", ""),
        "password": os.getenv("LOGIN_PASSWORD", ""),
    }
    cfg["db"]["user"] = os.getenv("DB_USER", "")
    cfg["db"]["password"] = os.getenv("DB_PASSWORD", "")

    # Optional tenant override (else taken from the login response)
    cfg["tenant_id"] = os.getenv("YALLE_TENANT_ID", "") or None

    # SAFETY: destructive / costly operations (AI chat, calendar writes) only
    # run when this is explicitly enabled. Default OFF, so a stray `pytest`
    # against a prod account cannot create data or send AI messages.
    cfg["allow_writes"] = os.getenv("YALLE_ALLOW_WRITES", "").lower() in ("1", "true", "yes")

    return cfg


def dig(data: dict, dotted_path: str, default=None):
    """Read a nested value by dot-path, e.g. dig(resp, 'data.access_token')."""
    cur = data
    for key in dotted_path.split("."):
        if isinstance(cur, dict) and key in cur:
            cur = cur[key]
        else:
            return default
    return cur
