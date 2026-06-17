# Yalle — Extracted Test Use-Case Catalog

Every test case implied by the application's documented behavior (token-protected
APIs, multi-turn AI conversations, calendar event management, API + DB
verification), plus the standard auth / negative / security cases any such app
needs.

**Verification layers**
- **API** — call the AI/login HTTP APIs directly.
- **UI** — drive the Next.js site in a real browser (Playwright).
- **DB** — confirm the record in the database.

Most functional cases are defined as **scenarios** in `data/scenarios/*.yaml`
and executed by the parametrized runners in `tests/`. Auth cases live in
`tests/auth/`. IDs below match the scenario/test ids.

---

## 1. Authentication & token handling  (`tests/auth/`, marker `auth`)

| ID | Use case | Layer | Expected |
|----|----------|-------|----------|
| AUTH-01 | Valid login returns a token | API | 2xx, non-empty token at configured field |
| AUTH-02 | Wrong password rejected | API | 400/401/403 |
| AUTH-03 | Unknown user rejected | API | 400/401/403/404 |
| AUTH-04 | Empty credentials rejected | API | 400/401/403/422 |
| AUTH-05 | Protected endpoint without token | API | 401/403 |
| AUTH-06 | Protected endpoint with malformed token | API | 401/403 |
| AUTH-07 | Token issued once is reused across calls | API | All session calls authorized |

## 2. Calendar event management  (`data/scenarios/calendar.yaml`, marker `calendar`)

| ID | Use case | Layer | Verify |
|----|----------|-------|--------|
| CAL-01 | Create event — AI asks for details across turns | API, UI | AI asks for title/date/time; row in DB |
| CAL-02 | Create event — all details in one message | API | AI confirms; row in DB |
| CAL-03 | Create event — natural-language date ("tomorrow 9am") | API | AI confirms creation |
| CAL-04 | List events for a day ("what's on my calendar?") | API | Reply contains the created event |
| CAL-05 | Reschedule an existing event | API | AI confirms updated time |
| CAL-06 | Cancel / delete an event | API | AI confirms cancellation |
| CAL-07 | Conflict / double-booking detection | API | AI warns about overlap |
| CAL-08 | Create a recurring event | API | AI confirms recurrence |

## 3. AI conversation behavior  (`data/scenarios/conversation.yaml`, marker `conversation`)

| ID | Use case | Layer | Verify |
|----|----------|-------|--------|
| CONV-01 | Multi-turn context retention (recall earlier fact) | API, UI | Later reply uses earlier info |
| CONV-02 | Capability / greeting question | API | Reply mentions calendar/help |
| CONV-03 | Out-of-scope request handled gracefully | API | Non-empty, sensible reply |
| CONV-04 | Ambiguous request → AI asks a clarifying question | API | AI asks for missing details |
| CONV-05 | Pronoun follow-up ("move it to 10:00") | API | AI applies change to prior event |

## 4. Negative & robustness  (`data/scenarios/negative.yaml`, marker `negative`)

| ID | Use case | Layer | Verify |
|----|----------|-------|--------|
| NEG-01 | Empty message | API | Handled; prompts for input, no crash |
| NEG-02 | Very long message | API | Handled, non-empty reply |
| NEG-03 | Special characters / emoji / HTML | API | Handled safely, non-empty reply |
| NEG-04 | Event in the past | API | AI warns or still confirms cleanly |
| NEG-05 | Impossible date (e.g. Feb 30) | API | AI flags invalid date |
| NEG-06 | Gibberish input | API | Graceful non-empty reply |
| NEG-07 | Injection-style content in a field | API, DB | Treated as literal text; DB intact |

## 5. Security  (`tests/auth/` + scenarios, marker `security`)

| ID | Use case | Layer | Verify |
|----|----------|-------|--------|
| SEC-01 | Every protected route requires a token | API | 401/403 without token (see AUTH-05/06) |
| SEC-02 | SQL-injection content is not executed | API, DB | Stored as text; table still queryable |
| SEC-03 | User cannot read another user's events* | API | Forbidden / not returned |

\* SEC-03 applies only if the app is multi-user; needs a second test account.

---

## 6. Read-only feature API coverage  (`data/readonly_endpoints.yaml`, marker `readonly`)

Feature-by-feature GET coverage, **calibrated and passing live** against prod
(safe — read only). One parametrized case per endpoint asserts a valid token
returns 200. **50 endpoints across ~19 features:**

| Feature | Endpoints (read) |
|---------|------------------|
| calendar | events, connections, settings, meeting-analyses |
| projects | projects, user-private-details, assigned-to-me |
| spaces | spaces, spaces-dropdown, space-analysis, space-list-analytics, accessible-hierarchy |
| teams | teams |
| documents | documents, documents-for-current-user |
| notifications | notifications, user-preferences, preference-matrix, recommended-defaults |
| dashboard | widget-catalog, customizations, overview-access, executive/personal-overview, team-performance |
| kpi | space-options |
| search | suggestions |
| lookup | lookups |
| knowledge-base | space, folders, documents, linkable-targets |
| chat-insights | scoped-group-chats |
| users | users, pages, pages-with-users, tenant-users, user-statistics |
| tenant | profile |
| email | my-email-accounts |
| ai-config | models, tenant-config |
| compliance | documents, rules, document-violations, overall-score, analysis-summary, most-violated-rules |
| onboarding | progress |
| pinned-items | my-list |

11 more endpoints from the code map returned non-200 at calibration (path/method
needs confirming — roles/permissions, folders, my-profile, user-options,
my-projects, kb-documents); they're kept visible (not dropped) and excluded from
the assert-200 suite. Re-calibrate any time with
`python scripts/calibrate_readonly.py`.

## 7. Write (CRUD) lifecycles  (GATED behind `YALLE_ALLOW_WRITES`)

Real create → (update) → delete lifecycles with **real request payloads**
extracted from the codebase. Never run on prod; enable on a non-prod env:
`YALLE_ENV=qa YALLE_ALLOW_WRITES=true pytest -m write`.

- `tests/live/test_calendar_crud.py` — calendar events.
- `tests/live/test_write_crud.py` — data-driven from `data/write_scenarios.yaml`,
  with prereq id discovery + auto-cleanup. 9 features:

  | Feature | Lifecycle |
  |---------|-----------|
  | knowledge-base folder | create → update → delete |
  | pinned item | create → delete |
  | space | create → update → delete |
  | project (needs spaceId) | create → update → delete |
  | folder (needs spaceId) | create → delete |
  | work-item/task (needs projectId) | create → update → delete |
  | project stage | create → delete (query-param delete) |
  | team (needs spaceId + creator) | create → delete |
  | compliance rule (enums + spaceId[]) | create → update → delete |

  Each prefixes records with `[autotest]` and deletes them in teardown.

## 8. Whole-surface auth enforcement  (`tests/live/test_api_auth_enforcement.py`, marker `security`)

The **complete API inventory** (all 45 endpoint files, ~390 endpoints) is in
`data/api_catalog.yaml`. For every testable endpoint (175 APP + auth-server,
all methods), an **unauthenticated** request must be rejected (status ≥ 400).
Safe on prod — `{id}` is a non-existent GUID and write bodies are empty, so the
auth gate rejects before anything can mutate. Re-probe with
`python scripts/calibrate_auth.py`.

### 🚩 Security findings (tracked, currently failing the ideal)
Two endpoints respond **200 without authentication**:
- `GET /app/multimodel-response/models` — leaks the full AI model list
  (providers, model names, cost tiers) to anonymous callers.
- `POST /app/multimodel-response/compare` — reaches business-logic validation
  with no auth check (gated only by input validation, not authentication).

These are tracked by `test_known_unauthenticated_findings` so the suite alerts
if the behavior changes. **Recommend the backend team add `[Authorize]` to the
multimodel-response controller.**

## How to extend
Add a use case = add an entry to the relevant `data/scenarios/*.yaml`. No new
code needed — the runner picks it up and parametrizes it automatically. Use
`${var}` to reference values from the scenario's `data` block.

## Cases that need product confirmation before they can assert strictly
These are scaffolded but intentionally lenient until the real API/UI is known:
CAL-03/05/06/07/08 (exact confirmation wording), CONV-03 (refusal policy),
NEG-04/05 (warn vs. reject), SEC-02/03 (multi-user model, DB side effects).
