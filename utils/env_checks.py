"""Helpers to decide whether the live API / website are configured, and
whether destructive/costly operations are permitted.

Used by fixtures and tests to SKIP (not fail) until things are set up.
"""


def is_api_configured(cfg: dict) -> bool:
    creds = cfg.get("credentials", {})
    return bool(
        cfg.get("auth_base_url")
        and cfg.get("api_base_url")
        and creds.get("username")
        and creds.get("password")
    )


def is_web_configured(cfg: dict) -> bool:
    creds = cfg.get("credentials", {})
    return bool(cfg.get("web_base_url") and creds.get("username") and creds.get("password"))


def writes_allowed(cfg: dict) -> bool:
    """True only when YALLE_ALLOW_WRITES is set — gates AI chat + calendar writes."""
    return bool(cfg.get("allow_writes"))
