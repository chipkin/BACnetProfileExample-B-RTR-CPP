# VeriBACnet results

The latest VeriBACnet run of this folder's project (`b-rtr-cpp`), summarised by
hand from that run's `report.json`. The run's own Results Folder (reports,
packet captures, wire logs) is not published: it holds the testing machine's
network addresses.

| | |
|---|---|
| Date | 2026-10-27 |
| VeriBACnet | 0.20.0 (test device stack 6.0.23.0) |
| CAS BACnet Stack (this example) | 6.0.23, `6.x` @ `69b6249f` |
| Profile | B-RTR (BACnet Router) |
| Transport | BACnet/IP; the test tool joins network 1 (Network Port 1, UDP 47842) |
| Tests selected | 98 |
| Result | **28 PASS, 26 FAIL, 0 ERROR, 44 SKIP** |

## How much of the profile was measured

54 of the 98 selected tests ran (passed or failed). Of the 44 that did not:
26 wait on the test tool or its scripts (they need a test device on both of the
router's networks at once, or a description of the second network the tool
cannot take from a single-port device, or a written value it cannot encode
yet), 3 could not read the device because of the broadcast problem below, 1
needs an operator, and 14 do not apply to this device (for example it creates
and deletes no objects, has no writable array, and sends no I-Could-Be-Router
or Router-Busy messages).

**22 of the 26 FAILs come from one stack defect, not from the router's own
function.** The CAS BACnet Stack relays the router's own broadcasts back and
forth between its two ports when the host hands them back to it, and the
device answers every copy. It starts with the first global-broadcast request
(the Who-Is of 9.33.1.2, then the Who-Is and Who-Has rows of 9.33.2.1 and
9.32.2.1) and then every later request times out. It is a CAS BACnet Stack
defect, reported to Chipkin. Run with those three rows left out, the other 95
tests give **44 PASS, 4 FAIL, 47 SKIP** and no storm; each of the three rows
passes on its own against a freshly started router. A scratch copy of this
example whose receive code drops datagrams from its own address, run with the
unchanged 98-test list, gives 47 PASS, 4 FAIL, 47 SKIP, so an own-address filter
removes the problem (that change is not made here).

The 4 FAILs that remain without the storm are all in the router rows and are
about the test tool having one network, not about the router:

- 10.2.2.2.4, 10.2.2.2.5, 10.2.2.2.6: the scripts need a second-network case in
  the description and FAIL when it is missing instead of skipping.
- 10.2.2.7.1: the script waits to see the router's search on the second
  network; the test tool cannot listen there. The router answers the test
  device correctly (Reject-Message-To-Network, reason 1, network 99).

## What was not measured

- **NM-RC-B** (the router function itself): 41 Clause 10 tests are selected
  (the project declares that the router routes between physical networks). Two
  PASS in this run and 6 FAIL; the unicast and broadcast routing rows
  (10.2.3.x, 10.2.4.x, 10.2.5, 10.2.6, 10.2.9 to 10.2.12) need a test device on
  both networks and SKIP. Run without the storm, the router answers
  Who-Is-Router-To-Network (no network, one known network, and a network it
  does not serve) and What-Is-Network-Number correctly on network 1. The
  example's own Wire Tests cover forwarding between the two networks (Linux; see
  `tests/README.md`).
- **DM-LM-B** (list manipulation, claimed beyond the B-RTR profile): the test
  tool selects no test for a BIBB outside the profile. Run by hand on its own,
  its 10 tests give 7 PASS and 3 SKIP (two look for a writable Multi-state
  Value, one needs a list that starts with two members).

## Not passing, and why

| Test | Result | Reason |
|---|---|---|
| 9.32.1.5, 9.32.1.7 to 9.32.1.13, 9.32.2.1, 9.32.2.2, 9.32.2.4, 7.3.1.2, 7.3.1.3, 7.3.1.15, 7.3.2.10.5, 7.3.2.10.9, 7.3.2.10.10, 7.3.2.14, 7.3.2.18.2, 7.3.2.46.5, 10.2.2.2.1, 10.2.2.2.2 | FAIL | The router stopped answering in time after the first global-broadcast request earlier in the run (the broadcast problem above). Without it, 9.32.1.12, 9.32.1.13, 7.3.2.10.9, 7.3.2.10.10 and 7.3.2.14 SKIP (operator needed, or does not apply) and the others PASS. |
| 10.2.2.2.4, 10.2.2.2.5, 10.2.2.2.6, 10.2.2.7.1 | FAIL | Need a test device on the router's second network (test tool). |
| 9.22.1.2, 9.22.1.5, 9.22.2.1 | SKIP | The device could not be read because of the broadcast problem; without it they PASS. |
| 9.22.1.3 | SKIP | The only writable property without a priority array is Group 1's member list, and the test tool cannot yet write a constructed value. |
| 10.2.1, 10.2.2.1, 10.2.3.x, 10.2.4.x, 10.2.5, 10.2.6, 10.2.9 to 10.2.12, 10.2.2.7.2, 10.2.2.7.3 | SKIP | Need a test device on both networks or a description of the second network (test tool). |
| 10.2.7 | SKIP | Needs an operator to reset the router. |
| 10.2.2.3, 10.2.2.4.x, 10.2.2.5.x | SKIP | Does not apply: this router does not send I-Could-Be-Router-To-Network or Router-Busy-To-Network. |
| 9.22.2.4, 9.22.2.10, 9.22.2.11, BTL 9.22.1.6, 7.3.2.10.3, 7.3.2.10.4, 7.3.2.10.6 | SKIP | Does not apply: no restricted-range REAL, no writable array, no optional-functionality property, no writable non-commandable Present_Value, no CreateObject / DeleteObject, no object other than the Device whose identifier can change. |
