#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""Run every B-RTR Wire Test, one after another, and report one result.

    python3 tests/run_wire_tests.py [--exe build/BACnetExampleBRTR] [--port 47880]

Exit code 0 = every check in every script passed. [KNOWN GAP] lines are reported
but do not fail the run (TODO.md). Three scripts capture the router's broadcasts
on its own UDP ports, which needs POSIX SO_REUSEADDR: on Windows they are
reported as SKIP (tests/README.md "Linux/macOS") and do not fail the run.
"""
import subprocess
import sys
from pathlib import Path

import rtr_setup as setup

TESTS = Path(__file__).resolve().parent
SCRIPTS = ["discovery_test.py", "configuration_test.py", "routing_test.py", "router_discovery_test.py", "broadcast_forwarding_test.py", "routing_table_test.py",
           "list_element_test.py", "dcc_test.py"]
# These bind a second socket on the router's own UDP port to see what it broadcasts.
# Windows refuses that (common/ binds with SO_EXCLUSIVEADDRUSE), so run them on Linux/macOS.
NEEDS_POSIX = {"routing_test.py", "router_discovery_test.py", "broadcast_forwarding_test.py"}


def main():
    args = setup.parser(__doc__).parse_args()
    outcomes = []
    skipped = []
    for script in SCRIPTS:
        print(f"\n===== {script} =====", flush=True)
        if sys.platform == "win32" and script in NEEDS_POSIX:
            print("SKIP: captures the router's broadcasts, which needs Linux/macOS (tests/README.md)")
            skipped.append(script)
            continue
        run = subprocess.run([sys.executable, "-B", str(TESTS / script), "--exe", args.exe, "--port", str(args.port)],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(run.stdout, end="", flush=True)
        totals = [line for line in run.stdout.splitlines() if "checks passed" in line]
        outcomes.append((script, run.returncode, totals[-1] if totals else "no summary"))

    print("\n===== summary =====")
    for script, returncode, totals in outcomes:
        print(f"{'PASS' if returncode == 0 else 'FAIL'}  {script:28} {totals}")
    for script in skipped:
        print(f"SKIP  {script:28} needs Linux/macOS")
    failed = [script for script, returncode, _ in outcomes if returncode != 0]
    passed = "ALL WIRE TESTS PASSED" + (f" ({len(skipped)} skipped on this platform)" if skipped else "")
    print(passed if not failed else f"FAILED: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
