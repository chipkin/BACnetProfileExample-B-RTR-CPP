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

Verified 2026-10-15 against the stack pin of the day, `6.x` @ `64b2cfac` (reports 6.0.23):
`routing_table_test.py` 8/8. At the current pin, `6.x` @ `1e7dffe2b` (reports 6.0.23), the
Wire Tests passed on Windows on 2026-11-01.

## Stack: I-Am-Router-To-Network in reply to Who-Is-Router-To-Network is unicast

cl. 6.4.2: I-Am-Router-To-Network "shall always be transmitted with a broadcast MAC
address", and cl. 6.6.3.2 says the reply goes "to the node that generated the request using a
broadcast MAC address". The stack sends it to the requester's own address. Its content is
right - it lists every network reachable through the router except those reached through
the port the request arrived on - only the addressing is wrong.
(`router_discovery_test.py`, KNOWN GAP on each port.) Filed as
[#3931](https://github.com/chipkin/cas-bacnet-stack/issues/3931): reported fixed in the
stack; not re-checked in this example.

## Stack: a router hears its own broadcasts (fixed at the pin)

When both Network Ports sit on one host, each port hears the other's broadcasts
and the stack used to forward them again, so a Who-Is or a forwarded broadcast
repeated thousands of times in one BTL run
([chipkin/cas-bacnet-stack#4604](https://github.com/chipkin/cas-bacnet-stack/issues/4604)).
The stack now drops a broadcast whose source is the receiving port's own
address, and the pinned stack, `6.x` @ `1e7dffe2b`, has that fix. At this pin the
Wire Tests and a VeriBACnet run passed on Windows.

## Coverage the test tool cannot reach

Some BTL rows for the router (Clause 10) need a test fixture on the second network
that a test tool running on the same host as both router ports does not have, so
they are skipped or cannot be judged; 10.2.13 and 10.2.14 have no script. These are
test-tool limits, not example faults.
