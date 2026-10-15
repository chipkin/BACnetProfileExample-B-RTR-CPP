# B-RTR wire-level tests

Scripts that prove the router does its job, by putting hand-built BACnet/IP
frames on the wire and checking the octets that come back. No BACnet library sits between the test and the router:
`rtr_wire.py` encodes and decodes the BVLC (Annex J), NPDU (clause 6) and APDU
(clause 20) itself, so a test says exactly what it sent and what it got.
Python 3 standard library only - nothing to `pip install`.

Every script starts the programs it needs, on one host:

```
client (127.0.0.1, ephemeral UDP port)
    |  network 1
router Network Port 1 "Vermilion"    UDP --port        (BACnetExampleBRTR)
router Network Port 2 "Vermilion 2"  UDP --port + 1
    |  network 2
B-SS-CPP device 389001               UDP --port + 2    (BACnetExampleBSS, routing_test.py only)
```

A BACnet/IP network is the devices sharing one UDP port on one subnet, so the
B-SS on its own UDP port is reached through the router by its address
(`DADR` = `127.0.0.1:<port + 2>`), not by a network-2 broadcast.

**Linux/macOS.** Two checks capture what the router *broadcasts*, with a
second socket on the router's own UDP port. POSIX `SO_REUSEADDR` allows that;
on Windows `common/` binds with `SO_EXCLUSIVEADDRUSE` on purpose, which refuses
it.

## Running

Build the router (README "Build") and, for `routing_test.py`, the
[B-SS-CPP](https://github.com/chipkin/BACnetProfileExample-B-SS-CPP) example
checked out next to this repository. Then, from the repository root:

```bash
python3 tests/rtr/routing_test.py --exe build/BACnetExampleBRTR \
    --peer-exe ../BACnetProfileExample-B-SS-CPP/build/BACnetExampleBSS
python3 tests/rtr/router_discovery_test.py --exe build/BACnetExampleBRTR
python3 tests/rtr/list_element_test.py --exe build/BACnetExampleBRTR
```

`--port` (default 47880) moves the whole set of UDP ports. Exit code 0 means
every check passed. A `[KNOWN GAP]` line is a requirement the router does not
meet yet because of a defect outside this example (the stack or `common/`); it
is reported on every run but does not fail it, and `TODO.md` says where it has
to be fixed. If one prints `[GAP CLOSED]`, the defect is fixed: make it a
counted check.

## `routing_test.py` - forwarding (NM-RC-B)

- **Control:** the B-SS answers a ReadProperty sent to it directly, so a
  failure below is the router's.
- **Forwarding:** ReadProperty(Device 389001, Object_Name) sent to Network Port
  1 with DNET = 2, DADR = the B-SS's address. The answer is a ComplexACK from
  Network Port 1 with SNET = 2 and SADR = the B-SS's address, carrying
  "Chipkin Example B-SS"; the B-SS logged the request arriving from Network
  Port 2.
- **Unreachable network:** the same request for DNET = 99 gets a
  Reject-Message-To-Network, reason 1, network 99, from Network Port 1.
- KNOWN GAP: the Who-Is-Router-To-Network(99) search on Network Port 2 before
  the reject (dropped by `common/`).

## `router_discovery_test.py` - router discovery (NM-RC-B)

- **Start-up:** I-Am-Router-To-Network broadcast on each port - networks 2 and
  3 on Network Port 1, network 1 on Network Port 2, never the network it is
  broadcast on - and Network-Number-Is(1) / (2) on the matching port.
- **Network_Number:** Network Port 1 reads 1, Network Port 2 reads 2, both
  `configured`.
- **Who-Is-Router-To-Network** (no DNET) to each port is answered with an
  I-Am-Router-To-Network that excludes the networks reached through that port.
- KNOWN GAP, on each port: that answer is unicast, not broadcast (the stack).

## `list_element_test.py` - DM-LM-B

On Group 1 "Olive": `List_Of_Group_Members` starts as [Analog Input 1:
Present_Value] and `Present_Value` reads Analog Input 1's 21.5 through it;
AddListElement of Multi-State Input 1 gets a SimpleACK and the list grows;
RemoveListElement of it gets a SimpleACK and the list shrinks back;
RemoveListElement of an element that is not there gets an Error, SERVICES /
LIST_ELEMENT_NOT_FOUND, and leaves the list alone.

## Each check fails without its feature

Run 2026-10-14 against stack `6.x` @ `e6de4ffd`:

| Without | Script | Checks that fail |
|---|---|---|
| The whole change: this repository's `main` (stack `abd4cee1`, no Group) | `routing_test.py` | The router answers the DNET = 2 request itself (Error, unknown-object) - not a ComplexACK, no SNET/SADR, nothing reaches the B-SS; no Reject for DNET = 99 |
| | `router_discovery_test.py` | Start-up lists networks 1 and 2 on both ports; Who-Is-Router-To-Network unanswered on both ports |
| | `list_element_test.py` | Every check: no Group object, AddListElement/RemoveListElement rejected |
| Network Port 2 created with network 1's number | `routing_test.py` | Not forwarded; nothing reaches the B-SS |
| | `router_discovery_test.py` | Network Port 2 reads Network_Number 1; Who-Is-Router-To-Network on port 2 unanswered |
| `AnnounceRouterToBothNetworks()` not called at start-up | `router_discovery_test.py` | No I-Am-Router-To-Network on either port |
| Network-Number-Is not sent on port 1 | `router_discovery_test.py` | Network-Number-Is(1) |
| Stack's Who-Is-Router-To-Network answer not excluding the ingress port | `router_discovery_test.py` | Both "excludes the ingress side" checks |
| `List_Of_Group_Members` not made writable | `list_element_test.py` | Both SimpleACKs (WRITE_ACCESS_DENIED), the list contents, the error code |
| AddListElement/RemoveListElement not enabled | `list_element_test.py` | All three list-element answers (Reject) |
