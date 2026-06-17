"""Write (CRUD) tests for the POST/PUT/DELETE APIs, using real payloads.

Each scenario: discover prereq ids -> create -> (update) -> delete (cleanup).
GATED behind YALLE_ALLOW_WRITES (require_writes), so it NEVER runs on prod.
Enable on a non-prod environment:

    YALLE_ENV=qa YALLE_ALLOW_WRITES=true pytest tests/live/test_write_crud.py
"""
from pathlib import Path

import pytest
import yaml

from core.write_runner import run_write_scenario

pytestmark = [pytest.mark.live, pytest.mark.write]

SCENARIOS = yaml.safe_load(
    (Path(__file__).resolve().parent.parent.parent / "data" / "write_scenarios.yaml").read_text()
)["scenarios"]
_params = [pytest.param(s, id=f"{s['feature']}:{s['name']}") for s in SCENARIOS]


@pytest.mark.parametrize("scenario", _params)
def test_write_crud(scenario, require_writes, api_client, auth_context):
    """Full create -> update -> delete lifecycle for a write endpoint."""
    base_vars = {
        "user_id": auth_context.user.get("id"),
        "user_name": auth_context.user.get("name") or auth_context.user.get("username"),
    }
    run_write_scenario(scenario, api_client, base_vars=base_vars)
