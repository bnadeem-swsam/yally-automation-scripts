"""Delete the records created by scripts/create_data.py (.auth/created_data.json)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.config import load_config                       # noqa: E402
from core.auth import login                              # noqa: E402
from core.api_client import ApiClient                    # noqa: E402
from core.write_runner import _subst                     # noqa: E402

cfg = load_config()
store = ROOT / ".auth" / "created_data.json"
if not store.exists():
    print("nothing to delete (.auth/created_data.json not found)")
    raise SystemExit(0)
records = json.loads(store.read_text())

auth = login(cfg["auth_base_url"], cfg["auth"], cfg["credentials"],
             tenant_id=cfg.get("tenant_id"), env=cfg["env"])
client = ApiClient(cfg["api_base_url"], cfg["timeouts"].get("request_seconds", 30), cfg["auth"])
client.set_auth(auth)

print(f"\n=== DELETE CREATED DATA   env={cfg['env']}   {len(records)} records ===\n")
remaining = []
for rec in records:
    vars = {"id": rec["id"], **(rec.get("vars") or {})}
    step = rec["delete"]
    path = _subst(step["path"].replace("{id}", "${id}"), vars)
    params = _subst(step.get("params"), vars) if "params" in step else None
    r = client.request(step["method"], path, params=params)
    ok = r.status_code in (200, 204)
    print(f"  [{'DELETED' if ok else 'FAIL ' + str(r.status_code)}] {rec['feature']}:{rec['name']}  id={rec['id']}")
    if not ok:
        remaining.append(rec)

store.write_text(json.dumps(remaining, indent=2))
print(f"\n{len(records) - len(remaining)} deleted, {len(remaining)} remaining.")
