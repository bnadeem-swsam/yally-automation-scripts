"""Send an UNAUTHENTICATED request to every endpoint in data/api_catalog.yaml
and report the status. A correctly-secured endpoint returns 401/403. Anything
2xx on a write would be a security hole (we use a non-existent GUID for {id}
and an empty body so nothing can actually mutate).

    python scripts/calibrate_auth.py
"""
import sys
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.config import load_config  # noqa: E402

cfg = load_config()
catalog = yaml.safe_load((ROOT / "data" / "api_catalog.yaml").read_text())
DUMMY_ID = "00000000-0000-0000-0000-000000000000"

BASES = {"APP": cfg["api_base_url"].rstrip("/"), "AUTHS": cfg["auth_base_url"].rstrip("/") + "/"}

testable = [e for e in catalog["endpoints"] if e["service"] in BASES]
print(f"\nUnauthenticated probe — {len(testable)} endpoints (APP + auth-server)\n")
print(f"{'STATUS':<7} {'METHOD':<7} PATH")
print("-" * 80)

counts, results, holes = {}, [], []
for e in testable:
    path = e["path"].replace("{id}", DUMMY_ID)
    url = BASES[e["service"]] + path
    try:
        r = requests.request(e["method"], url, json=({} if e["kind"] == "write" else None),
                             params=e.get("params"), timeout=25)
        code = r.status_code
    except Exception as ex:
        code = f"ERR({type(ex).__name__})"
    counts[code] = counts.get(code, 0) + 1
    results.append((code, e["method"], e["path"], e["kind"]))
    if isinstance(code, int) and code < 400:
        holes.append((e["method"], e["path"], code))

for code, method, path, kind in sorted(results, key=lambda r: str(r[0])):
    print(f"{str(code):<7} {method:<7} {path}")

print("\nStatus distribution:")
for code, n in sorted(counts.items(), key=lambda x: str(x[0])):
    print(f"  {code}: {n}")

if holes:
    print("\n!!! UNAUTHENTICATED SUCCESS (investigate) !!!")
    for method, path, code in holes:
        print(f"  {code} {method} {path}")
else:
    print("\nOK: no endpoint accepted an unauthenticated request.")
