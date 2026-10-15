# TODO / known gaps

Every gap below is outside this example - in the CAS BACnet Stack or in the series' shared
`common/` helper - and each is reported on every run of the wire-level tests as a
`[KNOWN GAP]` line (`tests/`), so the day one is fixed the test says so. None of them
stops a unicast request crossing the router: `tests/routing_test.py` proves a
ReadProperty from network 1 reaches a (Python-simulated) device on network 2 and its ComplexACK comes
back with SNET = 2.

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

## `common/` 3.0.0 drops a broadcast the stack sends with no address

`BACnetStack_RegisterCallbackSendMessageForPort`'s contract (`CASBACnetStackDLL.h`): "The
connection string is NULL with length 0 when the frame has no destination address - that
means broadcast on this data link." `common/CASExampleHelper.cpp`'s `HelperSendMessage`
returns 0 for any connection string shorter than 6 octets, so every such broadcast is lost.
The router sends one whenever it originates a broadcast itself rather than through a
`BACnetStack_Send*` call with an address:

- **The stack's own start-up I-Am-Router-To-Network** (cl. 6.6.2) - logged at start-up as
  `Failed to send the start-up IAmRouterToNetwork out portId=[1]` / `[2]`. `main.cpp`
  covers this by sending the start-up announcement itself, with an explicit broadcast
  address and the per-port network list (`AnnounceRouterToBothNetworks`).
- **The Who-Is-Router-To-Network search for an unknown DNET** (cl. 6.6.3.1/6.6.3.2): the
  router holds the message, tries to search on its other port, and after TOmin answers
  Reject-Message-To-Network reason 1. The reject reaches the client; the search never
  reaches the wire. (`routing_test.py`, KNOWN GAP.)
- **Forwarded broadcasts** - a remote broadcast (DNET = 2, no DADR) or a global broadcast
  (DNET = 0xFFFF) that the router must re-broadcast on its other port.

Fix in `common/`, not here: `HelperSendMessage` should send a length-0 broadcast to the local
broadcast address of the socket bound to `networkPortInstance`. `common/` is edited only in
`BACnetProfileExample-B-SS-CPP` and synced to every example (`AGENTS.md`).

## Stack: I-Am-Router-To-Network in reply to Who-Is-Router-To-Network is unicast

cl. 6.4.2: I-Am-Router-To-Network "shall always be transmitted with a broadcast MAC
address", and cl. 6.6.3.2 says the reply goes "to the node that generated the request using a
broadcast MAC address". The stack sends it to the requester's own address. Its content is
right - it lists every network reachable through the router except those reached through
the port the request arrived on - only the addressing is wrong.
(`router_discovery_test.py`, KNOWN GAP on each port.)

## Stack: `Routing_Table` reads, but not with cl. 12.56.62's content

Network Port `Routing_Table` (property 428) is readable in a customer build at this pin
([#2038](https://github.com/chipkin/cas-bacnet-stack/issues/2038) is fixed). Read from
either port it lists networks 1, 2 and 3, each with an empty MAC address. cl. 12.56.62
defines it as "the table of first hop routers to remote networks reachable through this
port": on Network Port 1 there is no other router at all, and on Network Port 2 the only
remote network is 3. So this example still does not enable it - a client would read a table
that is wrong for both ports.

## Stack: Network-Number-Is is attributed to the wrong Network Port

When Network Port 2 hears a Network-Number-Is(2) - its own start-up broadcast, looped back -
the stack logs `NetworkNumberIs: received configured number 2 conflicts with locally
configured number 1 - ignoring`: it resolved the ingress to Network Port 1
(`BACnetNetworkLayer::ProcessNetworkNumberIs` ->
`GetNetworkPortObjectInstanceFromNetworkParameters`). Harmless here, because both numbers are
configured; a port whose number is *learned* would take the other port's number.
