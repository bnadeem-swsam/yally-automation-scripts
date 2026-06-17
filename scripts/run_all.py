"""Run ALL Yally tests in sequence and print a per-phase summary.

Sequence:
  1. Offline framework checks      (pytest, no network)
  2. Login + read-only prod        (pytest live)
  3. Auth use cases                (pytest live)
  4. Feature read coverage (50)    (pytest live)
  5. Whole-surface auth enforcement(pytest live, ~80s)
  6. Authenticated API sweep+data  (scripts/run_api_tests.py)
  7. Project API drill-down        (scripts/test_project_apis.py)

Usage:
    python scripts/run_all.py            # full sequence
    python scripts/run_all.py --quick     # skip the slow auth-enforcement phase
    python scripts/run_all.py --pytest-only
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Always use the project venv interpreter (which has playwright/requests/etc),
# even if this script was launched with a different Python (e.g. anaconda base).
_VENV_PY = ROOT / ".venv" / "bin" / "python"
PY = str(_VENV_PY) if _VENV_PY.exists() else sys.executable
quick = "--quick" in sys.argv[1:]
pytest_only = "--pytest-only" in sys.argv[1:]

PHASES = [
    ("1. Offline framework checks",
     [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider",
      "tests/test_framework_smoke.py", "tests/test_scenario_engine_smoke.py"]),
    ("2. Login + read-only prod",
     [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/live/test_readonly_prod.py"]),
    ("3. Auth use cases",
     [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/auth/test_auth.py"]),
    ("4. Feature read coverage (50)",
     [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/live/test_readonly_features.py"]),
    ("5. Whole-surface auth enforcement",
     [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/live/test_api_auth_enforcement.py"]),
    ("6. Authenticated API sweep + data",
     [PY, "scripts/run_api_tests.py", "--no-data"]),
    ("7. Project API drill-down",
     [PY, "scripts/test_project_apis.py"]),
]
if quick:
    PHASES = [p for p in PHASES if not p[0].startswith("5.")]
if pytest_only:
    PHASES = [p for p in PHASES if p[1][:3] == [PY, "-m", "pytest"]]


def main() -> int:
    print(f"\n{'#'*78}\n# Yally — full test sequence ({len(PHASES)} phases)\n{'#'*78}")
    results = []
    overall_start = time.time()
    for title, cmd in PHASES:
        print(f"\n{'='*78}\n>>> {title}\n    $ {' '.join(c.replace(str(ROOT)+'/', '') for c in cmd)}\n{'='*78}")
        start = time.time()
        rc = subprocess.run(cmd, cwd=ROOT).returncode
        dur = time.time() - start
        results.append((title, rc, dur))
        print(f"--- {title}: {'PASS' if rc == 0 else 'FAIL'} ({dur:.1f}s)")

    total = time.time() - overall_start
    print(f"\n{'#'*78}\n# SEQUENCE SUMMARY\n{'#'*78}")
    for title, rc, dur in results:
        print(f"  [{'PASS' if rc == 0 else 'FAIL'}]  {title:<40} {dur:6.1f}s")
    failed = [t for t, rc, _ in results if rc != 0]
    print(f"{'-'*78}")
    print(f"  {len(results) - len(failed)}/{len(results)} phases passed in {total:.1f}s")
    if failed:
        print("  FAILED:", ", ".join(failed))
    print('#'*78)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
