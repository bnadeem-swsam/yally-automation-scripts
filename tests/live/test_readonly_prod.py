"""READ-ONLY live verification against the configured environment.

Safe to run against production: it performs a real login and only READS
(GET /app/calendar/events). No data is created, updated, or deleted, and no
AI messages are sent. Write/AI coverage lives behind YALLE_ALLOW_WRITES.
"""
import pytest
import requests

pytestmark = [pytest.mark.live]


@pytest.mark.smoke
def test_real_login_succeeds(auth_context):
    """Log in via the real Account/api/login endpoint and get a token."""
    assert auth_context.token
    assert auth_context.tenant_id
    assert auth_context.user.get("email")


def test_authorized_calendar_list_returns_200(api_client, config):
    """A valid token + tenant can read the calendar (shape sanity-checked)."""
    resp = api_client.get(config["calendar"]["list_path"])
    assert resp.status_code == 200, f"{resp.status_code}: {resp.text[:200]}"
    body = resp.json()
    assert isinstance(body, dict)
    assert "events" in body, f"unexpected response keys: {list(body)}"


def test_calendar_list_is_a_list(api_client, config):
    resp = api_client.get(config["calendar"]["list_path"])
    events = resp.json().get("events")
    assert isinstance(events, list)


def test_unauthenticated_request_is_rejected(config):
    url = config["api_base_url"].rstrip("/") + config["calendar"]["list_path"]
    resp = requests.get(url, timeout=30)
    assert resp.status_code in (401, 403), f"expected 401/403, got {resp.status_code}"


def test_invalid_token_is_rejected(config):
    url = config["api_base_url"].rstrip("/") + config["calendar"]["list_path"]
    resp = requests.get(url, headers={"Authorization": "Bearer invalid"}, timeout=30)
    assert resp.status_code in (401, 403), f"expected 401/403, got {resp.status_code}"
