"""Data-driven scenario engine.

A *scenario* is a multi-turn conversation plus optional DB verification,
defined in YAML (data/scenarios/*.yaml). One runner executes any scenario
against either the API layer or the browser UI layer, so adding a use case is
just adding YAML — no new test code.

Scenario shape:
    id: CAL-01
    title: ...
    area: calendar            # marker / grouping
    layers: [api, ui]         # which runners execute it
    requires_db: true         # run + verify the DB check
    data: { event: {title: "Team Sync", ...} }   # ${event.title} in turns
    turns:
      - say: "Create an event."
        expect_asks_for: [title, date, time]
      - say: "Title: ${event.title} ..."
        expect_keywords_any: [created, scheduled, added]
    db_check:
      where:    { title: "${event.title}", start_time: "${event.start_time}" }
      expected: { title: "${event.title}", start_time: "${event.start_time}" }
"""
import re
from pathlib import Path

import yaml

from utils.comparators import (
    asks_for_details,
    assert_keywords_present,
    assert_matches,
)
from utils.logger import get_logger

log = get_logger(__name__)

_VAR = re.compile(r"\$\{([^}]+)\}")


def _dig(data: dict, dotted: str):
    cur = data
    for key in dotted.split("."):
        cur = cur[key]
    return cur


def resolve(value, data: dict):
    """Recursively substitute ${a.b} references from `data` into value."""
    if isinstance(value, str):
        return _VAR.sub(lambda m: str(_dig(data, m.group(1))), value)
    if isinstance(value, dict):
        return {k: resolve(v, data) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, data) for v in value]
    return value


def load_scenarios(directory) -> list[dict]:
    """Load every scenario from all YAML files in a directory, sorted by id."""
    directory = Path(directory)
    scenarios: list[dict] = []
    if not directory.exists():
        return scenarios
    for path in sorted(directory.glob("*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for sc in doc.get("scenarios", []):
            sc.setdefault("_file", path.name)
            scenarios.append(sc)
    scenarios.sort(key=lambda s: s.get("id", ""))
    return scenarios


def _assert_turn(turn: dict, reply: str, data: dict, scenario_id: str) -> None:
    ctx = f"[{scenario_id}]"
    if turn.get("expect_non_empty"):
        assert reply and reply.strip(), f"{ctx} expected a non-empty reply"
    if "expect_asks_for" in turn:
        fields = resolve(turn["expect_asks_for"], data)
        assert asks_for_details(reply, fields), (
            f"{ctx} AI did not ask for {fields}. Reply: {reply!r}"
        )
    if "expect_keywords" in turn:
        assert_keywords_present(reply, resolve(turn["expect_keywords"], data))
    if "expect_keywords_any" in turn:
        assert_keywords_present(
            reply, resolve(turn["expect_keywords_any"], data), any_of=True
        )
    if "expect_not_keywords" in turn:
        banned = resolve(turn["expect_not_keywords"], data)
        present = [k for k in banned if k.lower() in (reply or "").lower()]
        assert not present, f"{ctx} reply contained banned terms {present}: {reply!r}"


def run_scenario(
    scenario: dict,
    send_fn,
    db_client=None,
    db_table: str | None = None,
    db_timeout: int = 10,
    db_interval: float = 1.0,
) -> None:
    """Execute one scenario.

    send_fn(message) -> reply_text   (works for both API and UI layers)
    db_client/db_table are used only when the scenario has a db_check and
    requires_db is honored by the caller.
    """
    sid = scenario.get("id", "?")
    data = scenario.get("data", {})
    db_check = scenario.get("db_check")

    table = where = None
    use_db = bool(db_check and db_client is not None)
    if use_db:
        table = db_table or db_check.get("table")
        where = resolve(db_check.get("where", {}), data)
        db_client.delete_where(table, where)  # start clean

    try:
        for turn in scenario.get("turns", []):
            message = resolve(turn["say"], data)
            reply = send_fn(message)
            _assert_turn(turn, reply, data, sid)

        if use_db:
            row = db_client.poll_for_record(
                table, where, timeout=db_timeout, interval=db_interval
            )
            assert row is not None, f"[{sid}] no DB record for {where} in {table}"
            if "expected" in db_check:
                assert_matches(resolve(db_check["expected"], data), row)
    finally:
        if use_db and where is not None:
            db_client.delete_where(table, where)  # leave clean for reruns
