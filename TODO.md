# TODO / known gaps

The one open gap below is outside this example, in the CAS BACnet Stack or in the
series' shared `common/` helper. It is reported on every run of the Wire Tests as a
`[KNOWN GAP]` line (`tests/`), so the day it is fixed the test says so (`[GAP CLOSED]`):
then turn it into a counted check and delete its entry here. Where a line has a `ref:`
tag, quote it when you contact Chipkin support.

It does not stop a request crossing the router: `tests/routing_test.py` proves a
ReadProperty from network 1 reaches a (Python-simulated) device on network 2 and its
ComplexACK comes back with SNET = 2, and `tests/broadcast_forwarding_test.py` proves a
Who-Is from network 1 (DNET = 2 or DNET = 0xFFFF) is re-broadcast on network 2 and the
device's I-Am comes back.

Verified 2026-11-01 against stack `6.x` @ `1e7dffe2b` (reports 6.0.23): the Wire Tests
passed on Windows, with the gap below reported.

## I-Am-Router-To-Network in reply to Who-Is-Router-To-Network is unicast

Cl. 6.4.2: I-Am-Router-To-Network "shall always be transmitted with a broadcast MAC
address", and cl. 6.6.3.2 says the reply goes "to the node that generated the request using a
broadcast MAC address". The answer reaches the requester's own address only. Its content is
right - it lists every network reachable through the router except those reached through
the port the request arrived on - only the addressing is wrong.
(`router_discovery_test.py`, KNOWN GAP on each port.) The stack's router replies are
marked as broadcasts, but the answer is addressed to the requester, and the shared
`common/` helper sends such a frame to that one address, as a unicast. Fix: change
`common/`, then copy it into every example. (ref: stack #3931)

## Open limits of the example

- **Both Network Ports are on one host.** When they share a host, each port hears the
  other's broadcasts. The stack drops a broadcast whose source is the receiving port's
  own address, so nothing is forwarded twice; on a real router each port is on its own
  network interface.
- **Network 3 is a demonstration route.** Nothing sits on it, so no packet is ever
  delivered over it; only its announcement and its `Routing_Table` entry are checked.
- **Some router conformance tests need a second host.** A test tool that runs on the
  same host as both router ports cannot place a test device on the second network the
  way some clause 10 router tests expect, so those tests cannot be run in this setup.
  These are limits of the test setup, not faults in the example.
