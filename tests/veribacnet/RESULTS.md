# VeriBACnet results

The latest VeriBACnet run of this folder's project (`b-rtr-cpp`), summarised by
hand from that run's `report.json`. The run's own Results Folder (reports,
packet captures, wire logs) is not published: it holds the testing machine's
network addresses.

| | |
|---|---|
| Date | 2026-10-30 |
| VeriBACnet | 0.20.0 (test device stack 6.0.23.0) |
| CAS BACnet Stack (this example) | 6.0.23, `6.x` @ `d9f394061` |
| Profile | B-RTR (BACnet Router) |
| Transport | BACnet/IP; the test tool joins network 1 (Network Port 1, UDP 47842) and network 2 (Network Port 2) |
| Tests selected | 108 |
| Result | **56 PASS, 2 FAIL, 0 ERROR, 50 SKIP** |

Run without the test tool's second network port, the same list gives 54 PASS,
2 FAIL, 52 SKIP.

## How much of the profile was measured

58 of the 108 selected tests ran (passed or failed). Of the 50 that did not:
26 wait on the test tool or its scripts (Clause 10 rows that need a description
of the second network, a router fixture the tool cannot take from this device, or
a test device on both networks at once, and a written value the tool cannot
encode yet), 5 need an operator, and 19 do not apply to this device (for example
it creates and deletes no objects, has no writable array, and sends no
I-Could-Be-Router or Router-Busy messages).

The earlier broadcast storm (the stack handing the router's own broadcasts back
to it) is fixed at this stack revision: the router log of a full run has 12
lines for the global-broadcast network instead of over 23000, and the 26 FAILs
it caused now pass.

## The 2 FAILs

Both are about the test tool, not the router:

- 10.2.2.7.1: the script waits to see the router's search on the second network,
  and the test tool cannot hear it when both run on one host. The router answers
  the test device correctly (Reject-Message-To-Network, reason 1, network 99).
- 10.2.2.7.3: the script fails, instead of skipping, when its fixture is missing.

## What was not measured

- **NM-RC-B** (the router function itself): the Clause 10 tests run for the
  router's answers (Who-Is-Router-To-Network, What-Is-Network-Number, Initialize-
  Routing-Table, and the unicast routing rows 10.2.3.2 and 10.2.3.5 with a test
  device on both networks). The broadcast routing rows (10.2.4.x, 10.2.9 to
  10.2.12), the hop-count and priority rows (10.2.5, 10.2.6), the start-up
  announcement rows (10.2.1, 10.2.2.1) and the downstream-locate rows (10.2.3.x
  not listed above) SKIP on the test tool's side. 10.2.13 and 10.2.14 have no
  script yet. The example's own Wire Tests cover forwarding between the two
  networks (Linux; see `tests/README.md`).
- **DM-LM-B** (list manipulation, claimed beyond the B-RTR profile): 9.14.1.x
  and 9.15.1.x run; 9.14.2.1, 9.15.2.1 and 9.15.2.2 SKIP (no writable Multi-state
  Value; the written list holds one element).

## Not passing, and why

| Test | Result | Reason |
|---|---|---|
| 10.2.2.7.1, 10.2.2.7.3 | FAIL | Test tool (above). |
| 9.22.1.3 | SKIP | The only writable property without a priority array is Group 1's member list, and the test tool cannot yet write a constructed value. |
| 10.2.1, 10.2.2.1, 10.2.2.2.4 to 10.2.2.2.6, 10.2.2.7.2, 10.2.3.1, 10.2.3.3, 10.2.3.4, 10.2.3.6.1, 10.2.3.6.2, 10.2.4.x, 10.2.5, 10.2.6, 10.2.9 to 10.2.12 | SKIP | Need a test device on both networks, a hearing test device on the second network, or a description of the second network (test tool). |
| 7.3.2.10.9, 7.3.2.10.10, 9.32.1.12, 9.32.1.13, 10.2.7 | SKIP | Need an operator (rename the device, change its identifier, reset the router). |
| 10.2.2.3, 10.2.2.4.x, 10.2.2.5.x | SKIP | Does not apply: this router does not send I-Could-Be-Router-To-Network or Router-Busy-To-Network. |
| 9.22.2.4, 9.22.2.10, 9.22.2.11, BTL 9.22.1.6, 9.14.2.1, 9.15.2.1, 9.15.2.2, 7.3.2.10.3, 7.3.2.10.4, 7.3.2.10.5, 7.3.2.10.6, 7.3.2.14 | SKIP | Does not apply: no restricted-range REAL, no writable array, no optional-functionality property, no writable non-commandable Present_Value, no writable Multi-state Value, no CreateObject / DeleteObject, only the Device's name and identifier can change, and Group 1 has one member. |
