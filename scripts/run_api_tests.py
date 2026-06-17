"""Standalone authenticated API tester for Yally.

Logs in (token stored to .auth/), then:
  1. AUTHENTICATED READS  — GET each feature endpoint with the token -> expect 200
  2. AUTH ENFORCEMENT     — call each endpoint WITHOUT a token        -> expect >= 400

Read-only and safe on prod. Prints a per-endpoint result + summary and exits
non-zero if anything fails.

    python scripts/run_api_tests.py                # both sections, all features
    python scripts/run_api_tests.py calendar       # only one feature (reads)
    python scripts/run_api_tests.py --reads-only    # skip the auth-enforcement section
    python scripts/run_api_tests.py --no-data       # don't print response previews
"""
import json
import sys
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.config import load_config        # noqa: E402
from core.auth import login                # noqa: E402
from core.api_client import ApiClient      # noqa: E402

OK, BAD = "PASS", "FAIL"
DUMMY_ID = "00000000-0000-0000-0000-000000000000"
KNOWN_UNAUTH_OK = {
    ("GET", "/app/multimodel-response/models"),
    ("POST", "/app/multimodel-response/compare"),
}

argv = sys.argv[1:]
reads_only = "--reads-only" in argv
no_data = "--no-data" in argv
feature = next((a for a in argv if not a.startswith("--")), None)


def preview(resp) -> str:
    if no_data:
        return ""
    try:
        body = resp.json()
    except ValueError:
        return f"  ({len(resp.content)} bytes, non-json)"
    if isinstance(body, dict):
        keys = ", ".join(list(body)[:5])
        n = len(body.get("items", body.get("events", [])) or []) if isinstance(body, dict) else ""
        return f"  keys: {keys}" + (f"  (count={n})" if n != "" else "")
    if isinstance(body, list):
        return f"  array[{len(body)}]"
    return ""


def main() -> int:
    cfg = load_config()
    print(f"\n{'='*78}\nYally API tests   env={cfg['env']}   base={cfg['api_base_url']}\n{'='*78}")

    # ---- LOGIN ----
    auth = login(cfg["auth_base_url"], cfg["auth"], cfg["credentials"],
                 tenant_id=cfg.get("tenant_id"), env=cfg["env"])
    client = ApiClient(cfg["api_base_url"], cfg["timeouts"].get("request_seconds", 30), cfg["auth"])
    client.set_auth(auth)
    print(f"\n[LOGIN] PASS  user={auth.user.get('email')}  tenant={auth.tenant_id}")
    print(f"        token acquired ({len(auth.token)} chars), stored in .auth/\n")

    passed = failed = 0
    failures = []

    # ---- 1. AUTHENTICATED READS ----
    print(f"{'-'*78}\n1) AUTHENTICATED READS (GET with token -> expect 200)\n{'-'*78}")
    reads = yaml.safe_load((ROOT / "data" / "readonly_endpoints.yaml").read_text())["endpoints"]
    reads = [e for e in reads if not e.get("disabled") and (not feature or e["feature"] == feature)]
    for e in reads:
        resp = client.get(e["path"], params=e.get("params"))
        ok = resp.status_code == 200
        passed, failed = (passed + 1, failed) if ok else (passed, failed + 1)
        if not ok:
            failures.append(f"READ {e['feature']}:{e['name']} -> {resp.status_code}")
        tag = OK if ok else BAD
        print(f"  [{tag}] {resp.status_code}  {e['feature']:<15} {e['path']}{preview(resp) if ok else ''}")

    # ---- 2. AUTH ENFORCEMENT ----
    if not reads_only:
        print(f"\n{'-'*78}\n2) AUTH ENFORCEMENT (no token -> expect >= 400)\n{'-'*78}")
        catalog = yaml.safe_load((ROOT / "data" / "api_catalog.yaml").read_text())["endpoints"]
        live = [e for e in catalog if e["service"] in ("APP", "AUTHS")
                and (not feature or e["feature"] == feature)]
        bases = {"APP": cfg["api_base_url"].rstrip("/"), "AUTHS": cfg["auth_base_url"].rstrip("/") + "/"}
        enforced = secured = findings = 0
        for e in live:
            url = bases[e["service"]] + e["path"].replace("{id}", DUMMY_ID)
            r = requests.request(e["method"], url, json=({} if e["kind"] == "write" else None),
                                 params=e.get("params"), timeout=25)
            is_finding = (e["method"], e["path"]) in KNOWN_UNAUTH_OK
            ok = (r.status_code >= 400) if not is_finding else (r.status_code < 400)
            enforced += 1
            if ok and not is_finding:
                secured += 1
            elif is_finding:
                findings += 1
                print(f"  [FINDING] {r.status_code}  {e['method']:<6} {e['path']}  (no-auth 200!)")
            else:
                failed += 1
                failures.append(f"AUTH {e['method']} {e['path']} -> {r.status_code} (expected >=400)")
                print(f"  [{BAD}] {r.status_code}  {e['method']:<6} {e['path']}  accepted UNAUTH")
        passed += secured
        print(f"\n  {secured}/{enforced} endpoints correctly reject unauthenticated calls; "
              f"{findings} known finding(s).")

    # ---- SUMMARY ----
    print(f"\n{'='*78}")
    print(f"SUMMARY: {passed} passed, {failed} failed")
    if failures:
        print("FAILURES:")
        for f in failures:
            print("  -", f)
    print('='*78)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
