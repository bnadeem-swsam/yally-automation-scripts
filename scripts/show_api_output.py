"""Log in and print the ACTUAL API response for each read endpoint to the
console (status + pretty JSON, truncated). Read-only — safe on prod.

    python scripts/show_api_output.py            # all read endpoints
    python scripts/show_api_output.py calendar   # only one feature
    python scripts/show_api_output.py --full      # do not truncate bodies
"""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.config import load_config        # noqa: E402
from core.auth import login                # noqa: E402
from core.api_client import ApiClient      # noqa: E402

args = [a for a in sys.argv[1:]]
full = "--full" in args
feature_filter = next((a for a in args if not a.startswith("--")), None)
MAX = 100_000 if full else 700

cfg = load_config()
catalog = yaml.safe_load((ROOT / "data" / "readonly_endpoints.yaml").read_text())["endpoints"]
endpoints = [e for e in catalog if not e.get("disabled")
             and (not feature_filter or e["feature"] == feature_filter)]

auth = login(cfg["auth_base_url"], cfg["auth"], cfg["credentials"], tenant_id=cfg.get("tenant_id"))
client = ApiClient(cfg["api_base_url"], cfg["timeouts"].get("request_seconds", 30), cfg["auth"])
client.set_auth(auth)

print(f"\n=== API OUTPUT  env={cfg['env']}  base={cfg['api_base_url']} ===")
print(f"Logged in as {auth.user.get('email')} (tenant {auth.tenant_id})\n")

for e in endpoints:
    resp = client.get(e["path"], params=e.get("params"))
    print("─" * 88)
    print(f"{e['feature']}:{e['name']}   GET {e['path']}   -> HTTP {resp.status_code}")
    try:
        body = json.dumps(resp.json(), indent=2, ensure_ascii=False)
    except ValueError:
        body = resp.text
    print(body if len(body) <= MAX else body[:MAX] + f"\n… [truncated, {len(body)} chars total]")
