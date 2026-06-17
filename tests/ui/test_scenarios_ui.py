"""Runs every UI-layer scenario through the real browser chat.

Skips (via the logged_in_chat fixture) until web_base_url + credentials +
real selectors are set.
"""
import pytest

from core.scenario import run_scenario
from tests.scenario_support import UI_PARAMS


@pytest.mark.scenario
@pytest.mark.ui
@pytest.mark.parametrize("scenario", UI_PARAMS)
def test_ui_scenario(scenario, logged_in_chat, db_client, config):
    chat = logged_in_chat

    def send_fn(message: str) -> str:
        before = chat.message_count()
        chat.send(message)
        return chat.wait_for_new_reply(before)

    needs_db = scenario.get("requires_db", False)
    timeouts = config["timeouts"]
    run_scenario(
        scenario,
        send_fn=send_fn,
        db_client=db_client if needs_db else None,
        db_table=config["db"]["calendar_table"],
        db_timeout=timeouts.get("db_poll_seconds", 10),
        db_interval=timeouts.get("db_poll_interval_seconds", 1),
    )
