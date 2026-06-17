# Yalle AI Test Automation

Python + Pytest framework for testing the Yalle AI workflows end to end:
login → multi-turn AI conversation → API response checks → database verification.

The stack under test is **ASP.NET** (backend), **Next.js** (frontend) and a
**Python AI** service. This framework is language-agnostic — it drives the
HTTP APIs and the database, so it works against any of them.

## Project layout

```
config/        environment URLs + API/web contract settings (no secrets)
core/          config loader, api_client, auth, ai_session, db_client, scenario engine
pages/         Playwright page objects (BasePage, LoginPage, ChatPage)
utils/         comparators (expected vs actual), logger, env checks
tests/         API/DB flows, auth tests, UI flows, scenario runners
data/scenarios/  the use-case catalog as YAML (data-driven)
docs/USE_CASES.md  human-readable catalog of every extracted use case
conftest.py    shared fixtures (token, db, ai session, browser/page)
```

### Use cases (data-driven)
Functional use cases live as YAML in `data/scenarios/` and are executed by
parametrized runners ([test_scenarios_api.py](tests/test_scenarios_api.py),
[ui/test_scenarios_ui.py](tests/ui/test_scenarios_ui.py)). **Adding a use case =
adding a YAML entry** — no new code. Areas covered: calendar CRUD, multi-turn
conversation, negative/robustness, security; plus explicit auth tests in
[tests/auth/](tests/auth/). The full list is in [docs/USE_CASES.md](docs/USE_CASES.md).

Two layers, one framework:
- **Browser UI** (Playwright) — drives the real Next.js site in `tests/ui/`.
- **API + DB** — hits the AI/login APIs and verifies the database in `tests/`.
Both share config, fixtures, test data, and the expected-vs-actual helpers.

## Setup

> Use Python 3.13 (not 3.14 yet — Playwright's `greenlet` has no 3.14 wheel).

```bash
cd "/Users/bnadeem/Desktop/|Yally Automation"
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium   # browser binary for UI tests

# install the DB driver for your database (see requirements.txt), e.g.
pip install psycopg2-binary        # PostgreSQL
# pip install pyodbc               # SQL Server (needs unixODBC + MS driver)

cp .env.example .env               # then fill in credentials
```

## Environments & safety

`YALLE_ENV` (in `.env`) selects an environment from `config/environments.yaml`:
`local` / `dev` / `qa` / `prod`. Auth and API base URLs are confirmed from the
web-consumer codebase.

> **The provided test account (`emaan.fatima@swsam.co.uk`, tenant "Swsam") only
> exists in PRODUCTION.** So `.env` currently points at `prod`.

**`YALLE_ALLOW_WRITES` is the safety switch.** When it is `false` (default),
every test that sends an AI message or creates/updates/deletes a calendar event
**skips** — so a stray `pytest` against the prod account cannot create data or
incur AI cost. Only enable it against a non-prod environment.

## Running

```bash
# Offline wiring checks — no network (engine, comparators, browser launch)
pytest tests/test_framework_smoke.py tests/test_scenario_engine_smoke.py

# READ-ONLY live verification against the active env (safe on prod):
#   login + auth checks + 50-endpoint feature-by-feature read coverage
pytest -m live

# Just the feature-by-feature read coverage
pytest -m readonly

# Whole-surface auth enforcement: every endpoint rejects unauthenticated calls
pytest -m security

# Re-probe endpoints and print observed status
python scripts/calibrate_readonly.py   # authenticated reads, per feature
python scripts/calibrate_auth.py       # unauthenticated, whole surface

# Auth use cases (read-only ones run; wrong-password is gated behind writes)
pytest -m auth

# Everything (writes/AI auto-skip unless YALLE_ALLOW_WRITES=true)
pytest

# Enable write + AI scenarios — ONLY on a non-prod env:
YALLE_ENV=qa YALLE_ALLOW_WRITES=true pytest -m "scenario or live"
```

Current status against prod (read-only): **login + token handling + calendar
read all green; all write/AI scenarios skip by design.**

## Real contracts (confirmed from the codebase)

- **Login** — `POST {auth_base_url}Account/api/login` with
  `{ userNameOrEmailAddress, password }`; returns `access_token` (+ `tenant`,
  `session_id`), or a `selection_required` response handled via `select-tenant`.
- **Authorized calls** — `Authorization: Bearer`, `X-Tenant-Id`, `Session-Id`,
  `Accept-Language`. App routes live under `{api_base_url}/app/...`.
- **Calendar** — read `GET /app/calendar/events`; write
  `POST/PUT/DELETE /app/calendar/internal-events` (`startDateTime`/`endDateTime`
  ISO-8601 UTC).
- **AI chat** — `POST /app/global-chat/chat/stream`, **SSE streaming**
  (`data: {type, content}`), conversation id via `context.conversation_id`.
  **The AI does not create calendar events** (no tool integration), so there is
  no "ask the AI to make an event" flow.

## Still open / next

1. **A non-prod (QA/dev) test account** to exercise the write + AI scenarios
   safely. Then run `YALLE_ENV=qa YALLE_ALLOW_WRITES=true pytest`.
2. **SSE chat client** — `core/ai_session.py` still assumes a JSON reply; it
   needs an SSE reader for the streaming `/chat/stream` endpoint before AI
   scenarios pass (only matters once writes are enabled on non-prod).
3. **UI tests** run against `https://localhost:3000` (the app runs locally) —
   not reachable from a remote runner; run them on the dev machine.
4. **DB verification** — connection details for the target env if you want
   DB-level assertions in addition to API checks.
