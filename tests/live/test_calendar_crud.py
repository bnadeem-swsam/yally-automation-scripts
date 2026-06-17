"""Calendar CRUD lifecycle against the real Core API (WRITE — gated).

Uses the confirmed endpoints from calendarApi.ts:
  POST   /app/calendar/internal-events        (create)
  GET    /app/calendar/events                 (list/verify)
  PUT    /app/calendar/internal-events/{id}   (update)
  DELETE /app/calendar/internal-events/{id}   (delete)

Gated behind YALLE_ALLOW_WRITES (require_writes), so it NEVER runs on prod by
default. Enable only on a non-prod env:
    YALLE_ENV=qa YALLE_ALLOW_WRITES=true pytest tests/live/test_calendar_crud.py
"""
import uuid

import pytest

pytestmark = [pytest.mark.live, pytest.mark.calendar]

CREATE = "/app/calendar/internal-events"
LIST = "/app/calendar/events"


def _event_payload():
    suffix = uuid.uuid4().hex[:8]
    return {
        "title": f"[autotest] Sync {suffix}",
        "description": "Created by automated test; safe to delete.",
        "startDateTime": "2026-09-01T10:00:00.000Z",
        "endDateTime": "2026-09-01T10:30:00.000Z",
        "isAllDay": False,
        "color": "blue",
    }


@pytest.fixture
def created_event(require_writes, api_client):
    """Create an event, yield it, and always delete it afterwards."""
    payload = _event_payload()
    resp = api_client.post(CREATE, json=payload)
    assert resp.status_code in (200, 201), f"create failed: {resp.status_code} {resp.text[:200]}"
    event = resp.json()
    event_id = event.get("id")
    assert event_id, f"no id in create response: {event}"
    yield {"id": event_id, "payload": payload, "body": event}
    # teardown
    api_client.request("DELETE", f"{CREATE}/{event_id}")


@pytest.mark.ai  # not AI, but groups it as a write-path test for filtering
def test_create_event_returns_id(created_event):
    assert created_event["id"]
    assert created_event["body"].get("title") == created_event["payload"]["title"]


def test_created_event_appears_in_list(created_event, api_client):
    resp = api_client.get(LIST, params={"startDate": "2026-09-01", "endDate": "2026-09-02"})
    assert resp.status_code == 200
    titles = [e.get("title") for e in resp.json().get("events", [])]
    assert created_event["payload"]["title"] in titles, "created event not found in list"


def test_update_event(created_event, api_client):
    new_payload = dict(created_event["payload"])
    new_payload["title"] = created_event["payload"]["title"] + " (updated)"
    resp = api_client.request("PUT", f"{CREATE}/{created_event['id']}", json=new_payload)
    assert resp.status_code in (200, 204), f"update failed: {resp.status_code} {resp.text[:200]}"


def test_delete_event(require_writes, api_client):
    """Full create→delete, asserting the row is gone from the list."""
    payload = _event_payload()
    created = api_client.post(CREATE, json=payload)
    assert created.status_code in (200, 201)
    event_id = created.json()["id"]

    deleted = api_client.request("DELETE", f"{CREATE}/{event_id}")
    assert deleted.status_code in (200, 204), f"delete failed: {deleted.status_code}"

    listing = api_client.get(LIST, params={"startDate": "2026-09-01", "endDate": "2026-09-02"})
    titles = [e.get("title") for e in listing.json().get("events", [])]
    assert payload["title"] not in titles, "event still present after delete"
