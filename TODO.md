# TODO / known gaps

The one open gap below is outside this example, in the CAS BACnet Stack. It is reported
on every run of the wire-level tests as a `[KNOWN GAP]` line (`tests/`), so the day it is
fixed the test says so. It does not stop a request crossing the router: `tests/routing_test.py` proves a
ReadProperty from network 1 reaches a (Python-simulated) device on network 2 and its ComplexACK comes
back with SNET = 2, and `tests/broadcast_forwarding_test.py` proves a Who-Is from network 1
(DNET = 2 or DNET = 0xFFFF) is re-broadcast on network 2 and the device's I-Am comes back.

Fixed: `common/` up to 3.1.0 dropped every broadcast the stack hands its send callback with
no connection string - the stack's own start-up I-Am-Router-To-Network, the
Who-Is-Router-To-Network search before a Reject-Message-To-Network, and every forwarded
remote or global broadcast. `common/` 3.2.0 sends them to the port's local broadcast
address (`common/CHANGELOG.md`); the tests that reported it as a gap are now counted
checks.

Fixed by moving the stack pin to `6.x` @ `64b2cfac` (2026-10-15), which carries the
customer-build link fix ([#3850](https://github.com/chipkin/cas-bacnet-stack/issues/3850)) that
held the pin at `e6de4ffd`:

- `Routing_Table` is per port and lists only remote networks
  ([#2511](https://github.com/chipkin/cas-bacnet-stack/issues/2511)): Network Port 1 reads an
  empty list, Network Port 2 reads network 3 - cl. 12.56.62's "first hop routers to remote
  networks reachable through this port". The stack enables it itself while routing is on.
  Now a counted check (`tests/routing_table_test.py`).
- Network-Number-Is is attributed to the port it arrived on
  ([#3815](https://github.com/chipkin/cas-bacnet-stack/issues/3815)): the `conflicts with
  locally configured number 1` warning is gone. Now a counted check
  (`tests/routing_table_test.py`).

Verified 2026-10-15 against the pinned stack, `6.x` @ `64b2cfac` (reports 6.0.23), and again
2026-10-26 at the current pin, `6.x` @ `69b6249f` (reports 6.0.23): `routing_table_test.py` 8/8.

## Stack: I-Am-Router-To-Network in reply to Who-Is-Router-To-Network is unicast

cl. 6.4.2: I-Am-Router-To-Network "shall always be transmitted with a broadcast MAC
address", and cl. 6.6.3.2 says the reply goes "to the node that generated the request using a
broadcast MAC address". The stack sends it to the requester's own address. Its content is
right - it lists every network reachable through the router except those reached through
the port the request arrived on - only the addressing is wrong.
(`router_discovery_test.py`, KNOWN GAP on each port.) Filed as
[#3931](https://github.com/chipkin/cas-bacnet-stack/issues/3931).

## Stack: a router hears its own broadcasts and can storm

When both Network Ports sit on one host, each port hears the other's broadcasts
and the stack forwards them again, so a Who-Is or a forwarded broadcast can
repeat many times (thousands of log lines in one BTL run). Requests still cross
the router. Tracked at
[chipkin/cas-bacnet-stack#4604](https://github.com/chipkin/cas-bacnet-stack/issues/4604)
(ref: `chipkin/cas-bacnet-stack#4604`). A `common/` filter that drops datagrams
from the device's own address would avoid it; that change is not made in this
release.

## Coverage gaps the test tool still reports

The BTL run for this release still has FAIL rows, 22 of them caused by the storm
above. The others are test-tool gaps, not example faults: 10.2.2.2.4 to 10.2.2.7.1
fail where the tool lacks a second-network fixture (ref:
`chipkin/chipkin-bacnet-testing-tool#361`); Clause 10 fixture and
`servicesExecuted` gates skip rows and 10.2.13 / 10.2.14 have no script (ref:
`chipkin/chipkin-bacnet-testing-tool#735`); DM-LM-B is claimed beyond the profile
and selects no test (ref: `chipkin/chipkin-bacnet-testing-tool#736`); 9.14.2.1 /
9.15.2.1 and 9.22.1.3 skip (refs: `chipkin/chipkin-bacnet-testing-tool#172`,
`#681`).
