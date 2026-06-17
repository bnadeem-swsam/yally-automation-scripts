"""Offline checks for the scenario engine — no live API/DB needed.

Drives run_scenario with a scripted fake "AI" so we can prove variable
substitution, multi-turn flow, and the assertion vocabulary all work, and
that every YAML scenario loads and is well-formed.
"""
import pytest

from core.scenario import load_scenarios, resolve, run_scenario
from tests.scenario_support import ALL_SCENARIOS, SCEN_DIR


@pytest.mark.smoke
def test_variable_substitution():
    data = {"event": {"title": "Team Sync", "time": "10:00"}}
    assert resolve("Title: ${event.title} @ ${event.time}", data) == "Title: Team Sync @ 10:00"
    assert resolve({"t": "${event.title}"}, data) == {"t": "Team Sync"}


@pytest.mark.smoke
def test_runner_executes_multi_turn_with_fake_ai():
    sent = []
    replies = iter([
        "Sure — what's the title, date and time?",
        "Your event 'Team Sync' has been created.",
    ])

    def fake_send(message):
        sent.append(message)
        return next(replies)

    scenario = {
        "id": "DEMO-01",
        "data": {"event": {"title": "Team Sync", "date": "2026-07-01", "time": "10:00"}},
        "turns": [
            {"say": "Create an event.", "expect_asks_for": ["title", "date", "time"]},
            {
                "say": "Title: ${event.title}, Date: ${event.date}, Time: ${event.time}",
                "expect_keywords_any": ["created", "scheduled"],
            },
        ],
    }
    run_scenario(scenario, send_fn=fake_send)

    # Second message had its variables substituted before sending.
    assert sent[1] == "Title: Team Sync, Date: 2026-07-01, Time: 10:00"


@pytest.mark.smoke
def test_runner_raises_on_failed_expectation():
    scenario = {
        "id": "DEMO-FAIL",
        "turns": [{"say": "hi", "expect_keywords": ["definitely-not-present"]}],
    }
    with pytest.raises(AssertionError):
        run_scenario(scenario, send_fn=lambda m: "hello there")


@pytest.mark.smoke
def test_all_yaml_scenarios_load_and_are_wellformed():
    scenarios = load_scenarios(SCEN_DIR)
    assert scenarios, "no scenarios found in data/scenarios/"
    ids = [s.get("id") for s in scenarios]
    assert all(ids), "every scenario needs an id"
    assert len(ids) == len(set(ids)), f"duplicate scenario ids: {ids}"
    for s in scenarios:
        assert s.get("turns"), f"{s.get('id')} has no turns"
        assert "area" in s, f"{s.get('id')} missing area"
        for turn in s["turns"]:
            assert "say" in turn, f"{s.get('id')} has a turn with no 'say'"


@pytest.mark.smoke
def test_expected_scenario_count():
    # Guards against accidentally dropping a use case from the catalog.
    assert len(ALL_SCENARIOS) >= 18, f"only {len(ALL_SCENARIOS)} scenarios loaded"
