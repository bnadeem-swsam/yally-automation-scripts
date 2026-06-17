"""Probe every read-only endpoint in data/readonly_endpoints.yaml against the
active environment (read-only, safe) and print the observed HTTP status per
feature. Use this to calibrate expected statuses for the live feature tests.

    python scripts/calibrate_readonly.py
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import load_config            # noqa: E402
from core.auth import login                    # noqa: E402
from core.api_client import ApiClient          # noqa: E402

cfg = load_config()
catalog = yaml.safe_load((ROOT / "data" / "readonly_endpoints.yaml").read_text())
endpoints = catalog["endpoints"]

auth = login(cfg["auth_base_url"], cfg["auth"], cfg["credentials"], tenant_id=cfg.get("tenant_id"))
client = ApiClient(cfg["api_base_url"], cfg["timeouts"].get("request_seconds", 30), cfg["auth"])
client.set_auth(auth)

print(f"\nEnv: {cfg['env']}  |  base: {cfg['api_base_url']}  |  endpoints: {len(endpoints)}\n")
print(f"{'STATUS':<7} {'FEATURE':<15} {'NAME':<28} PATH")
print("-" * 90)

counts = {}
results = []
for ep in endpoints:
    try:
        resp = client.get(ep["path"], params=ep.get("params"))
        code = resp.status_code
    except Exception as e:  # network/other
        code = f"ERR({type(e).__name__})"
    counts[code] = counts.get(code, 0) + 1
    results.append((code, ep["feature"], ep["name"], ep["path"]))

# group print by feature
for code, feat, name, path in sorted(results, key=lambda r: (str(r[1]), str(r[2]))):
    print(f"{str(code):<7} {feat:<15} {name:<28} {path}")

print("\nStatus distribution:")
for code, n in sorted(counts.items(), key=lambda x: str(x[0])):
    print(f"  {code}: {n}")
