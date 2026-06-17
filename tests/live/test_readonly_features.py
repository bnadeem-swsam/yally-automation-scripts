"""Feature-by-feature READ-ONLY API coverage against the live backend.

Each enabled endpoint in data/readonly_endpoints.yaml is hit with a valid
token and asserted to return 200. GET only — safe to run on prod. Calibrated:
50 endpoints across ~19 features currently return 200.
"""
from pathlib import Path

import pytest
import yaml

pytestmark = [pytest.mark.live, pytest.mark.readonly]

CATALOG = yaml.safe_load(
    (Path(__file__).resolve().parent.parent.parent / "data" / "readonly_endpoints.yaml").read_text()
)
ALL = CATALOG["endpoints"]
ENABLED = [e for e in ALL if not e.get("disabled")]
DISABLED = [e for e in ALL if e.get("disabled")]

_enabled_params = [pytest.param(e, id=f"{e['feature']}:{e['name']}") for e in ENABLED]


@pytest.mark.parametrize("ep", _enabled_params)
def test_feature_endpoint_is_readable(ep, api_client):
    """A valid token can read the feature endpoint (HTTP 200)."""
    resp = api_client.get(ep["path"], params=ep.get("params"))
    assert resp.status_code == 200, (
        f"{ep['feature']}:{ep['name']} {ep['path']} -> {resp.status_code} "
        f"{resp.text[:160]}"
    )
    # Body should be valid JSON (object or array); empty is tolerated.
    if resp.content:
        try:
            resp.json()
        except ValueError:
            pytest.fail(f"{ep['path']} returned non-JSON: {resp.text[:120]}")


def test_readonly_coverage_summary():
    """Document coverage so nothing is silently dropped."""
    features = sorted({e["feature"] for e in ENABLED})
    print(
        f"\nRead-only coverage: {len(ENABLED)} endpoints across "
        f"{len(features)} features: {', '.join(features)}"
    )
    print(f"Needs-fix (non-200 at calibration): {len(DISABLED)}")
    assert len(ENABLED) >= 45, f"expected broad coverage, only {len(ENABLED)} enabled"


def test_known_needs_fix_endpoints_are_documented():
    """The non-200 endpoints stay visible with their observed status + reason."""
    for e in DISABLED:
        assert "observed" in e, f"{e['feature']}:{e['name']} disabled without observed status"
