"""Create real data via the write APIs (create-only; records are KEPT).

Runs the create step of each scenario in data/write_scenarios.yaml, prints the
created id, and saves all created records to .auth/created_data.json so they
can be cleaned up later with:  python scripts/delete_created_data.py

This WRITES to whatever env is active. All records are prefixed "[autotest]".
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.config import load_config                                   # noqa: E402
from core.auth import login                                          # noqa: E402
from core.api_client import ApiClient                                # noqa: E402
from core.write_runner import _pick, _call, _extract_id             # noqa: E402

cfg = load_config()
auth = login(cfg["auth_base_url"], cfg["auth"], cfg["credentials"],
             tenant_id=cfg.get("tenant_id"), env=cfg["env"])
client = ApiClient(cfg["api_base_url"], cfg["timeouts"].get("request_seconds", 30), cfg["auth"])
client.set_auth(auth)
base_vars = {"user_id": auth.user.get("id"), "user_name": auth.user.get("name")}

scenarios = yaml.safe_load((ROOT / "data" / "write_scenarios.yaml").read_text())["scenarios"]
print(f"\n=== CREATE DATA   env={cfg['env']}   user={auth.user.get('email')} ===\n")

created = []
for sc in scenarios:
    sid = f"{sc['feature']}:{sc['name']}"
    vars = dict(base_vars)
    try:
        for p in sc.get("prereqs", []):
            r = client.get(p["get"], params=p.get("params"))
            if r.status_code != 200:
                raise RuntimeError(f"prereq {p['get']} -> {r.status_code}")
            vars[p["as"]] = _pick(r.json(), p["pick"])
        r = _call(client, sc["create"], vars)
        if r.status_code in (200, 201):
            nid = _extract_id(r.json() if r.content else {}, sc.get("id_field"))
            created.append({"feature": sc["feature"], "name": sc["name"], "id": nid,
                            "delete": sc["delete"], "vars": {"projectId": vars.get("projectId")}})
            print(f"  [CREATED] {sid:<28} id={nid}")
        else:
            print(f"  [FAIL {r.status_code}] {sid:<28} {r.text[:160]}")
    except Exception as e:
        print(f"  [SKIP] {sid:<28} {e}")

out = ROOT / ".auth" / "created_data.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(created, indent=2))
print(f"\nCreated {len(created)} records. Saved ids -> {out}")
print("Clean up later with:  python scripts/delete_created_data.py")
