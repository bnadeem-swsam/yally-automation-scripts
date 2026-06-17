"""Runs every API-layer scenario from data/scenarios/ through the AI API.

Skips (via the api_client fixture) until ai_base_url + credentials are set.
"""
import pytest

from core.scenario import run_scenario
from tests.scenario_support import API_PARAMS


@pytest.mark.scenario
@pytest.mark.parametrize("scenario", API_PARAMS)
def test_api_scenario(scenario, ai_session, db_client, config):
    needs_db = scenario.get("requires_db", False)
    timeouts = config["timeouts"]
    run_scenario(
        scenario,
        send_fn=lambda message: ai_session.send(message).text,
        db_client=db_client if needs_db else None,
        db_table=config["db"]["calendar_table"],
        db_timeout=timeouts.get("db_poll_seconds", 10),
        db_interval=timeouts.get("db_poll_interval_seconds", 1),
    )
