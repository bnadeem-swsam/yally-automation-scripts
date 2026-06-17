"""First use case: create a calendar event through the AI, end to end.

Flow:
  login (fixture) -> ask question -> ask to create event -> AI asks for details
  -> send details -> verify AI confirmation -> verify DB row -> compare values.
"""
from pathlib import Path

import pytest
import yaml

from utils.comparators import (
    asks_for_details,
    assert_keywords_present,
    assert_matches,
)

DATA = Path(__file__).resolve().parent.parent.parent / "data"


def _load(rel: str) -> dict:
    with open(DATA / rel, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@pytest.fixture(scope="module")
def payload():
    return _load("payloads/calendar_event.yaml")


@pytest.fixture(scope="module")
def expected():
    return _load("expected/calendar_event.yaml")


@pytest.mark.ai
@pytest.mark.db
@pytest.mark.calendar
def test_create_calendar_event(ai_session, db_client, config, payload, expected):
    event = payload["event"]
    table = config["db"]["calendar_table"]
    key_cols = config["db"]["calendar_key_columns"]

    # Build the DB lookup key from the event data
    where = {col: event[col] for col in key_cols}

    # Clean any leftover row from a previous run, then ensure cleanup after.
    db_client.delete_where(table, where)

    try:
        # 1. Ask the AI an opening question
        ai_session.send(payload["opening_question"])

        # 2. Ask the AI to create a calendar event
        reply = ai_session.send(payload["create_request"])

        # 3. The AI should ask for the missing details
        assert asks_for_details(reply.text, expected["ai_asks_for"]), (
            f"AI did not ask for details. Reply: {reply.text!r}"
        )

        # 4. Send the requested details in one message
        details = f"Title: {event['title']}, Date: {event['date']}, Time: {event['time']}"
        confirm = ai_session.send(details)

        # 5. Verify the AI confirmed creation (intent match, not exact text)
        assert_keywords_present(
            confirm.text, expected["ai_confirms_keywords"], any_of=True
        )

        # 6. Verify the DB record exists (poll for async writes)
        timeouts = config["timeouts"]
        row = db_client.poll_for_record(
            table,
            where,
            timeout=timeouts.get("db_poll_seconds", 10),
            interval=timeouts.get("db_poll_interval_seconds", 1),
        )
        assert row is not None, f"No DB record found for {where} in {table}"

        # 7. Compare expected vs actual on the stored row
        assert_matches(expected["db_record"], row)

    finally:
        # Teardown: keep the environment clean for reruns
        db_client.delete_where(table, where)
