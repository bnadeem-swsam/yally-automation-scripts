"""Authenticated test of the PROJECT APIs, with response output.

Logs in, lists projects to obtain a real project id (and a space id), then
calls every project read endpoint with that id and prints status + JSON.
Read-only — safe on prod.

    python scripts/test_project_apis.py            # preview bodies (~600 chars)
    python scripts/test_project_apis.py --full      # full bodies
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.config import load_config        # noqa: E402
from core.auth import login                # noqa: E402
from core.api_client import ApiClient      # noqa: E402

FULL = "--full" in sys.argv[1:]
MAX = 100_000 if FULL else 600


def show(client, name, path, params=None):
    resp = client.get(path, params=params)
    ok = resp.status_code == 200
    print("\n" + "─" * 90)
    print(f"[{'PASS' if ok else 'FAIL'}] {resp.status_code}  {name}")
    print(f"        GET {path}" + (f"   params={params}" if params else ""))
    try:
        body = json.dumps(resp.json(), indent=2, ensure_ascii=False)
    except ValueError:
        body = resp.text
    print(body if len(body) <= MAX else body[:MAX] + f"\n… [truncated, {len(body)} chars]")
    return ok, resp


def first_id(resp, *fields):
    """Pull an id from a list/paged response."""
    try:
        data = resp.json()
    except ValueError:
        return None
    items = data.get("items", data) if isinstance(data, dict) else data
    if isinstance(items, list) and items:
        row = items[0]
        for f in fields:
            if f in row:
                return row[f]
        return row.get("id")
    return None


def main() -> int:
    cfg = load_config()
    auth = login(cfg["auth_base_url"], cfg["auth"], cfg["credentials"],
                 tenant_id=cfg.get("tenant_id"), env=cfg["env"])
    client = ApiClient(cfg["api_base_url"], cfg["timeouts"].get("request_seconds", 30), cfg["auth"])
    client.set_auth(auth)
    print(f"\n{'='*90}\nPROJECT API TESTS   env={cfg['env']}   user={auth.user.get('email')}\n{'='*90}")

    results = []

    # ---- discover a real project id + space id ----
    ok, projects_resp = show(client, "projects.list", "/app/project/projects")
    results.append(ok)
    pid = first_id(projects_resp, "id", "projectId")
    ok, spaces_resp = show(client, "spaces.list (for space id)", "/app/space/spaces")
    results.append(ok)
    sid = first_id(spaces_resp, "id", "spaceId")
    print(f"\n>>> using project_id={pid}   space_id={sid}\n")

    # ---- no-id project reads ----
    for name, path in [
        ("projects.user-private-details", "/app/project/user-private-project-details"),
        ("projects.assigned-to-me", "/app/project-task/assigned-to-me"),
    ]:
        results.append(show(client, name, path)[0])

    # ---- id-based project reads ----
    if pid:
        for name, path in [
            ("projects.details",          f"/app/project/project-details/{pid}"),
            ("projects.epics",            f"/app/project/project-epics/{pid}"),
            ("projects.user-stories",     f"/app/project/project-user-stories/{pid}"),
            ("projects.tasks",            f"/app/project/project-tasks/{pid}"),
            ("projects.first-childs",     f"/app/project/project-first-childs/{pid}"),
            ("projects.associated-users", f"/app/project/{pid}/associated-user-with-project"),
            ("projects.teams-assigned",   f"/app/project/teams-assigned-to-project/{pid}"),
            ("projects.stages",           f"/app/project-stage/project-stages-by-project-id/{pid}"),
        ]:
            results.append(show(client, name, path)[0])
    else:
        print("!! no project id found — skipping id-based endpoints")

    # ---- space-scoped project read ----
    if sid:
        results.append(show(client, "projects.by-space", f"/app/project/projects-by-space-id/{sid}")[0])

    passed = sum(1 for r in results if r)
    print(f"\n{'='*90}\nSUMMARY: {passed}/{len(results)} project endpoints returned 200\n{'='*90}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
