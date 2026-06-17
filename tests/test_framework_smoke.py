"""Framework wiring checks. These run WITHOUT any live API or DB, so you can
verify the scaffold is healthy before the real endpoints are connected.
"""
import pytest

from core.config import load_config, dig
from utils.comparators import (
    asks_for_details,
    assert_keywords_present,
    match_subset,
)


@pytest.mark.smoke
def test_config_loads():
    cfg = load_config()
    assert cfg["env"]
    assert "auth" in cfg and "ai" in cfg and "db" in cfg


@pytest.mark.smoke
def test_dig_reads_nested_path():
    body = {"data": {"access_token": "abc123"}}
    assert dig(body, "data.access_token") == "abc123"
    assert dig(body, "data.missing", default="x") == "x"


@pytest.mark.smoke
def test_keyword_and_intent_matching():
    reply = "Sure! What's the title, date and time of the event?"
    assert asks_for_details(reply, ["title", "date", "time"])
    assert_keywords_present(reply, ["title", "date"])
    assert_keywords_present("Event created!", ["created", "scheduled"], any_of=True)


@pytest.mark.smoke
def test_subset_match_reports_mismatches():
    expected = {"title": "Team Sync", "start_time": "2026-07-01 10:00:00"}
    good = {"id": 5, "title": "Team Sync", "start_time": "2026-07-01 10:00:00"}
    bad = {"id": 6, "title": "Team Sync", "start_time": "2026-07-02 09:00:00"}
    assert match_subset(expected, good) == []
    assert match_subset(expected, bad)  # non-empty -> mismatch detected
