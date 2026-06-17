"""Authentication & token-handling use cases (AUTH-01..07).

Confirmed against the real Yally login API (Account/api/login) and the
protected Core API route (/app/calendar/events). All checks here are
READ-ONLY except the wrong-password case, which is gated behind writes
because repeated failures can lock the real account.
"""
import pytest
import requests

from core.auth import login
from utils.env_checks import is_api_configured


@pytest.fixture(autouse=True)
def _require_api(config):
    if not is_api_configured(config):
        pytest.skip("API not configured: set credentials + auth_base_url/api_base_url.")


def _login_url(config) -> str:
    return config["auth_base_url"].rstrip("/") + "/" + config["auth"]["login_path"]


def _protected_url(config) -> str:
    return config["api_base_url"].rstrip("/") + config["calendar"]["list_path"]


def _post_login(config, username, password) -> requests.Response:
    return requests.post(
        _login_url(config),
        json={
            config["auth"]["username_field"]: username,
            config["auth"]["password_field"]: password,
            "rememberMe": False,
            "timezone": "UTC",
        },
        headers={"Accept-Language": "en"},
        timeout=config["timeouts"].get("request_seconds", 30),
    )


@pytest.mark.auth
@pytest.mark.live
def test_auth01_valid_login_returns_token(auth_context):
    assert auth_context.token, "expected a non-empty access token"
    assert auth_context.tenant_id, "expected a tenant id from the login response"


@pytest.mark.auth
def test_auth03_unknown_user_rejected(config):
    resp = _post_login(config, "no-such-user@example.com", "whatever123")
    assert resp.status_code in (400, 401, 403, 404), f"unexpected: {resp.status_code}"


@pytest.mark.auth
def test_auth04_empty_credentials_rejected(config):
    resp = _post_login(config, "", "")
    assert resp.status_code in (400, 401, 403, 422), f"unexpected: {resp.status_code}"


@pytest.mark.auth
@pytest.mark.security
@pytest.mark.live
def test_auth05_protected_route_without_token(config):
    resp = requests.get(_protected_url(config), timeout=30)
    assert resp.status_code in (401, 403), (
        f"protected route allowed without token: {resp.status_code}"
    )


@pytest.mark.auth
@pytest.mark.security
@pytest.mark.live
def test_auth06_malformed_token_rejected(config):
    resp = requests.get(
        _protected_url(config),
        headers={"Authorization": "Bearer clearly-not-valid"},
        timeout=30,
    )
    assert resp.status_code in (401, 403), f"unexpected: {resp.status_code}"


@pytest.mark.auth
@pytest.mark.live
def test_auth07_token_reused_across_calls(api_client, config):
    """The session client logged in once; a read-only call stays authorized."""
    resp = api_client.get(config["calendar"]["list_path"])
    assert resp.status_code == 200, f"reused token was rejected: {resp.status_code}"


@pytest.mark.auth
def test_auth02_wrong_password_rejected(require_writes, config):
    """Gated: repeated wrong-password attempts can LOCK the real account."""
    resp = _post_login(config, config["credentials"]["username"], "definitely-wrong-pw")
    assert resp.status_code in (400, 401, 403), f"unexpected: {resp.status_code}"
