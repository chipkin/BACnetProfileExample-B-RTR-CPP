# TODO / known gaps

Every gap below is outside this example - in the CAS BACnet Stack or in the series' shared
`common/` helper - and each is reported on every run of the wire-level tests as a
`[KNOWN GAP]` line (`tests/`), so the day one is fixed the test says so. None of them
stops a request crossing the router: `tests/routing_test.py` proves a
ReadProperty from network 1 reaches a (Python-simulated) device on network 2 and its ComplexACK comes
back with SNET = 2, and `tests/broadcast_forwarding_test.py` proves a Who-Is from network 1
(DNET = 2 or DNET = 0xFFFF) is re-broadcast on network 2 and the device's I-Am comes back.

Fixed: `common/` up to 3.1.0 dropped every broadcast the stack hands its send callback with
no connection string - the stack's own start-up I-Am-Router-To-Network, the
Who-Is-Router-To-Network search before a Reject-Message-To-Network, and every forwarded
remote or global broadcast. `common/` 3.2.0 sends them to the port's local broadcast
address (`common/CHANGELOG.md`); the tests that reported it as a gap are now counted
checks.

Verified 2026-10-14 against the pinned stack, `6.x` @ `e6de4ffd` (6.0.23).

## Stack pin: the `6.x` tip does not link outside a test-tool build

`origin/6.x` @ `4b27bd56` (2026-10-09) fails to link any customer build:
`undefined symbol: (anonymous namespace)::RecordTypedGetDecline(...)` from
`source/BACnetBusinessLogic.cpp` - the function is defined only inside
`#ifdef BACNET_STACK_TESTTOOL` but called unconditionally. Filed and fixed as
[stack issue #3850](https://github.com/chipkin/cas-bacnet-stack/issues/3850), on
`issues/runbook` only; it has not reached `6.x`.

So this example pins the previous `6.x` promotion, `e6de4ffd` (2026-09-26), which already
carries both fixes this example needs: one BACnet/IP datalink instance per Network Port
object, so two IPv4 router ports forward between each other
([#2037](https://github.com/chipkin/cas-bacnet-stack/issues/2037)), and AddListElement /
RemoveListElement compiled into `STACK_OPTION_TARGET_FULL`
([#2033](https://github.com/chipkin/cas-bacnet-stack/issues/2033)). Move to the `6.x` tip once
it contains #3850.

## Stack: I-Am-Router-To-Network in reply to Who-Is-Router-To-Network is unicast

cl. 6.4.2: I-Am-Router-To-Network "shall always be transmitted with a broadcast MAC
address", and cl. 6.6.3.2 says the reply goes "to the node that generated the request using a
broadcast MAC address". The stack sends it to the requester's own address. Its content is
right - it lists every network reachable through the router except those reached through
the port the request arrived on - only the addressing is wrong.
(`router_discovery_test.py`, KNOWN GAP on each port.) Filed as
[#3931](https://github.com/chipkin/cas-bacnet-stack/issues/3931).

## Stack: `Routing_Table` reads, but not with cl. 12.56.62's content

Network Port `Routing_Table` (property 428) is readable in a customer build at this pin
([#2038](https://github.com/chipkin/cas-bacnet-stack/issues/2038) is fixed). Read from
either port it lists networks 1, 2 and 3, each with an empty MAC address. cl. 12.56.62
defines it as "the table of first hop routers to remote networks reachable through this
port": on Network Port 1 there is no other router at all, and on Network Port 2 the only
remote network is 3. So this example still does not enable it - a client would read a table
that is wrong for both ports.

Already fixed upstream, after this pin: [#2511](https://github.com/chipkin/cas-bacnet-stack/issues/2511) (squash `5472c6e1a`, in `6.x`)
makes Routing_Table per port and drops directly connected networks. When the pin moves past it,
re-read both ports and enable the property if the content is right.

## Stack: Network-Number-Is is attributed to the wrong Network Port

When Network Port 2 hears a Network-Number-Is(2) - its own start-up broadcast, looped back -
the stack logs `NetworkNumberIs: received configured number 2 conflicts with locally
configured number 1 - ignoring`: it resolved the ingress to Network Port 1
(`BACnetNetworkLayer::ProcessNetworkNumberIs` ->
`GetNetworkPortObjectInstanceFromNetworkParameters`). Harmless here, because both numbers are
configured; a port whose number is *learned* would take the other port's number.

Already fixed upstream, after this pin: [#3815](https://github.com/chipkin/cas-bacnet-stack/issues/3815) (squash `1b846ef3`, in `6.x`)
resolves Network-Number-Is to the port the frame arrived on. Re-check the log line when the pin
moves past it.
