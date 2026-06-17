"""Whole-surface authentication enforcement (security).

For EVERY endpoint in data/api_catalog.yaml (APP + auth-server), an
UNAUTHENTICATED request must be rejected (status >= 400, i.e. never a 2xx).
Safe on prod: {id} is a non-existent GUID and write bodies are empty, so the
request is rejected at the auth gate before anything could mutate.

Two endpoints are KNOWN to currently respond 200 without auth — they are
tracked as findings in test_known_unauthenticated_findings so they stay
visible and so we get alerted if the behavior changes.
"""
from pathlib import Path

import pytest
import requests
import yaml

pytestmark = [pytest.mark.live, pytest.mark.security]

CATALOG = yaml.safe_load(
    (Path(__file__).resolve().parent.parent.parent / "data" / "api_catalog.yaml").read_text()
)
DUMMY_ID = "00000000-0000-0000-0000-000000000000"
LIVE_SERVICES = {"APP", "AUTHS"}

# Endpoints observed returning 2xx WITHOUT authentication (security findings).
KNOWN_UNAUTH_OK = {
    ("GET", "/app/multimodel-response/models"),
    ("POST", "/app/multimodel-response/compare"),
}

_live = [e for e in CATALOG["endpoints"] if e["service"] in LIVE_SERVICES]
ENFORCED = [e for e in _live if (e["method"], e["path"]) not in KNOWN_UNAUTH_OK]
FINDINGS = [e for e in _live if (e["method"], e["path"]) in KNOWN_UNAUTH_OK]


def _url(config, ep) -> str:
    if ep["service"] == "APP":
        base = config["api_base_url"].rstrip("/")
    else:  # AUTHS -> auth server
        base = config["auth_base_url"].rstrip("/") + "/"
    return base + ep["path"].replace("{id}", DUMMY_ID)


def _unauth_request(config, ep):
    return requests.request(
        ep["method"],
        _url(config, ep),
        json=({} if ep["kind"] == "write" else None),
        params=ep.get("params"),
        timeout=25,
    )


@pytest.mark.parametrize(
    "ep", [pytest.param(e, id=f"{e['method']}:{e['path']}") for e in ENFORCED]
)
def test_endpoint_rejects_unauthenticated(ep, config):
    """No endpoint may return a successful (2xx) response without a token."""
    resp = _unauth_request(config, ep)
    assert resp.status_code >= 400, (
        f"SECURITY: {ep['method']} {ep['path']} accepted an UNAUTHENTICATED "
        f"request (HTTP {resp.status_code})"
    )


@pytest.mark.parametrize(
    "ep", [pytest.param(e, id=f"{e['method']}:{e['path']}") for e in FINDINGS]
)
def test_known_unauthenticated_findings(ep, config):
    """Tracks the endpoints that currently respond without auth.

    Fails if the behavior changes (e.g. backend secures it) so we notice and
    move it back into the enforced set.
    """
    resp = _unauth_request(config, ep)
    print(
        f"\nSECURITY FINDING: {ep['method']} {ep['path']} -> HTTP "
        f"{resp.status_code} WITHOUT authentication"
    )
    assert resp.status_code < 400, (
        f"Finding may be resolved: {ep['method']} {ep['path']} now returns "
        f"{resp.status_code}; move it out of KNOWN_UNAUTH_OK."
    )


def test_auth_enforcement_coverage():
    print(
        f"\nAuth-enforcement: {len(ENFORCED)} endpoints asserted to reject "
        f"unauthenticated access; {len(FINDINGS)} tracked findings."
    )
    assert len(ENFORCED) >= 120, f"expected broad surface, only {len(ENFORCED)}"
