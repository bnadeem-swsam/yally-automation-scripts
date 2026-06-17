"""Real Yally login: POST {auth_base_url}Account/api/login.

Confirmed against src/lib/api/utils/loginApi.ts. The endpoint returns either a
single-tenant token response, or a `selection_required` response when the
account spans multiple tenants (then we exchange via select-tenant).
"""
from dataclasses import dataclass

import requests

from core.config import dig
from core.token_store import save_token
from utils.logger import get_logger

log = get_logger(__name__)


@dataclass
class AuthContext:
    token: str
    tenant_id: str | None
    session_id: str | None
    user: dict


def _post(url: str, payload: dict, locale: str, timeout: int) -> dict:
    resp = requests.post(
        url, json=payload,
        headers={"Content-Type": "application/json", "Accept-Language": locale},
        timeout=timeout,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Login call failed: {resp.status_code} {resp.text[:300]}")
    return resp.json()


def login(auth_base_url: str, auth_cfg: dict, credentials: dict,
          tenant_id: str | None = None, timeout: int = 30,
          env: str | None = None, persist: bool = True) -> AuthContext:
    """Authenticate and return an AuthContext (token + tenant + session).

    On success the token is persisted to .auth/ (git-ignored) unless
    persist=False. `env` labels the stored file; defaults to the auth host.
    """
    base = (auth_base_url or "").rstrip("/") + "/"
    locale = auth_cfg.get("locale", "en")

    payload = {
        auth_cfg.get("username_field", "userNameOrEmailAddress"): credentials.get("username"),
        auth_cfg.get("password_field", "password"): credentials.get("password"),
        "rememberMe": False,
        "timezone": "UTC",
    }
    if tenant_id:
        payload["tenantId"] = tenant_id

    data = _post(base + auth_cfg["login_path"], payload, locale, timeout)

    # Multi-tenant: exchange the selection token for a real token.
    if data.get("selection_required"):
        tenants = data.get("tenants", [])
        chosen = tenant_id or (tenants[0]["tenantId"] if tenants else None)
        if not chosen:
            raise RuntimeError("Tenant selection required but no tenant available.")
        log.info("Tenant selection required; choosing %s", chosen)
        data = _post(
            base + auth_cfg["select_tenant_path"],
            {"selectionToken": data["selection_token"], "tenantId": chosen},
            locale, timeout,
        )

    token = dig(data, auth_cfg.get("token_field", "access_token"))
    if not token:
        raise RuntimeError(f"No token in login response. Keys: {list(data)}")

    tenant = data.get(auth_cfg.get("tenant_field", "tenant"))
    resolved_tenant = tenant.get("id") if isinstance(tenant, dict) else tenant
    session_id = data.get(auth_cfg.get("session_field", "session_id"))
    user = data.get("user", {}) or {}

    log.info("Login OK as %s (tenant=%s)", user.get("email") or user.get("username"), resolved_tenant)
    ctx = AuthContext(token=token, tenant_id=resolved_tenant, session_id=session_id, user=user)

    if persist:
        label = env or base.split("//")[-1].strip("/").split("/")[0]  # auth host
        try:
            path = save_token(ctx, env=label, auth_base_url=base)
            log.info("Token stored at %s", path)
        except Exception as exc:  # never fail a login because caching failed
            log.warning("Could not persist token: %s", exc)

    return ctx
