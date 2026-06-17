"""End-to-end UI flow: log into the website, ask the AI to create a calendar
event through the chat UI, then verify the row was written to the database.

Skips automatically until web_base_url, credentials, and real selectors are set.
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


@pytest.mark.ui
@pytest.mark.db
@pytest.mark.calendar
def test_create_calendar_event_via_ui(logged_in_chat, db_client, config, payload, expected):
    chat = logged_in_chat
    event = payload["event"]
    table = config["db"]["calendar_table"]
    key_cols = config["db"]["calendar_key_columns"]
    where = {col: event[col] for col in key_cols}

    # Start clean, ensure cleanup afterwards.
    db_client.delete_where(table, where)

    try:
        # 1. Ask the AI to create an event (through the browser chat box)
        before = chat.message_count()
        chat.send(payload["create_request"])
        reply = chat.wait_for_new_reply(before)

        # 2. The AI should ask for the details
        assert asks_for_details(reply, expected["ai_asks_for"]), (
            f"AI did not ask for details. Reply: {reply!r}"
        )

        # 3. Provide the details in the chat
        before = chat.message_count()
        details = f"Title: {event['title']}, Date: {event['date']}, Time: {event['time']}"
        chat.send(details)
        confirm = chat.wait_for_new_reply(before)

        # 4. AI confirms creation (intent match, not exact text)
        assert_keywords_present(confirm, expected["ai_confirms_keywords"], any_of=True)

        # 5. Verify the DB record (poll for async writes)
        timeouts = config["timeouts"]
        row = db_client.poll_for_record(
            table,
            where,
            timeout=timeouts.get("db_poll_seconds", 10),
            interval=timeouts.get("db_poll_interval_seconds", 1),
        )
        assert row is not None, f"No DB record found for {where} in {table}"

        # 6. Compare expected vs actual on the stored row
        assert_matches(expected["db_record"], row)

    finally:
        db_client.delete_where(table, where)
