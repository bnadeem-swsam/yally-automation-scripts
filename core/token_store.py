"""Persists auth to a git-ignored .auth/ folder every time we log in.

Writes:
  .auth/token-<env>.json   latest token for that environment
  .auth/latest.json        the most recent login (any env)
  .auth/history.jsonl      append-only audit line per login (no token value)

The access token is sensitive, so .auth/ is git-ignored. Passwords are never
stored.
"""
import base64
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUTH_DIR = ROOT / ".auth"


def _decode_exp(token: str):
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload)).get("exp")
    except Exception:
        return None


def save_token(ctx, env: str = "default", auth_base_url: str = "") -> Path:
    """Write the auth context to .auth/. Returns the per-env file path."""
    AUTH_DIR.mkdir(exist_ok=True)
    now = int(time.time())
    exp = _decode_exp(ctx.token)
    record = {
        "env": env,
        "auth_base_url": auth_base_url,
        "username": (ctx.user or {}).get("email") or (ctx.user or {}).get("username"),
        "tenant_id": ctx.tenant_id,
        "session_id": ctx.session_id,
        "access_token": ctx.token,
        "token_type": "Bearer",
        "fetched_at": now,
        "fetched_at_iso": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
        "expires_at": exp,
        "expires_in_seconds": (exp - now) if exp else None,
    }
    per_env = AUTH_DIR / f"token-{env}.json"
    per_env.write_text(json.dumps(record, indent=2))
    (AUTH_DIR / "latest.json").write_text(json.dumps(record, indent=2))
    # audit trail without the token value
    audit = {k: record[k] for k in ("env", "username", "tenant_id", "session_id",
                                     "fetched_at_iso", "expires_at")}
    with open(AUTH_DIR / "history.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(audit) + "\n")
    return per_env


def load_token(env: str = "default") -> dict | None:
    path = AUTH_DIR / f"token-{env}.json"
    if path.exists():
        return json.loads(path.read_text())
    return None
