# B-RTR Wire Tests

Tests that drive the running router over BACnet/IP from outside it and fail
when its Profile Function - forwarding between networks - is removed. They put
hand-built frames on the wire and check the octets that come back. They are
written against the series' shared harness in [`../wiretest/`](../wiretest/README.md)
(vendored, like `common/`); everything specific to this router is here.
Python 3 standard library only - nothing to `pip install`.

## Running

Build the router (README "Build"), then from the repository root:

```bash
python3 tests/run_wire_tests.py --exe build/BACnetExampleBRTR
```

It runs the three scripts below one after another and ends with
`ALL WIRE TESTS PASSED` (exit 0) or the scripts that failed. Each script also
runs on its own with the same `--exe` / `--port` options. `--port` (default
47880) moves the whole set of UDP ports.

**Linux/macOS.** Two checks capture what the router *broadcasts*, with a second
socket on the router's own UDP port. POSIX `SO_REUSEADDR` allows that; on
Windows `common/` binds with `SO_EXCLUSIVEADDRUSE` on purpose, which refuses it.

A `[KNOWN GAP]` line is a requirement the router does not meet yet because of a
defect outside this example (the stack or `common/`). It is reported on every
run but does not fail it; `TODO.md` says where it has to be fixed. If one
prints `[GAP CLOSED]`, that defect is fixed: make it a counted check.

## The setup

All on one host (`rtr_setup.py`):

```
client (127.0.0.1, ephemeral UDP port)
    |  network 1
router Network Port 1 "Vermilion"    UDP --port        (BACnetExampleBRTR)
router Network Port 2 "Vermilion 2"  UDP --port + 1
    |  network 2
simulated Peer, device 389001        UDP --port + 2    (wiretest.SimulatedDevice)
```

The Peer is Python (`wiretest.SimulatedDevice`), never another example's
binary. A BACnet/IP network is the devices sharing one UDP port on one subnet,
so the Peer on its own UDP port is reached through the router by its address
(`DADR` = `127.0.0.1:<port + 2>`), not by a network-2 broadcast.

## `routing_test.py` - forwarding (NM-RC-B)

- **Control:** the Peer answers a ReadProperty sent to it directly, so a
  failure below is the router's.
- **Forwarding:** ReadProperty(Device 389001, Object_Name) sent to Network Port
  1 with DNET = 2, DADR = the Peer's address. The Peer receives it from Network
  Port 2 with SNET = 1; the answer is a ComplexACK from Network Port 1 with
  SNET = 2 and SADR = the Peer's address, carrying the Peer's name.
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

| Without | Script | Result |
|---|---|---|
| The whole change: this repository's `main` (stack `abd4cee1`, no Group) | `routing_test.py` | 3/9 - the router answers the DNET = 2 request itself (Error, unknown-object): not a ComplexACK, no SNET/SADR, nothing reaches the Peer; no Reject for DNET = 99 |
| | `router_discovery_test.py` | 7/12 - start-up lists networks 1 and 2 on both ports; Who-Is-Router-To-Network unanswered on both ports |
| | `list_element_test.py` | 0/9 - no Group object; AddListElement/RemoveListElement rejected |
| Network Port 2 created with network 1's number | `routing_test.py` | Not forwarded; nothing reaches the Peer |
| | `router_discovery_test.py` | Network Port 2 reads Network_Number 1; Who-Is-Router-To-Network on port 2 unanswered |
| `AnnounceRouterToBothNetworks()` not called at start-up | `router_discovery_test.py` | No I-Am-Router-To-Network on either port |
| Network-Number-Is not sent on port 1 | `router_discovery_test.py` | Network-Number-Is(1) |
| Stack's Who-Is-Router-To-Network answer not excluding the ingress port | `router_discovery_test.py` | Both "excludes the ingress side" checks |
| `List_Of_Group_Members` not made writable | `list_element_test.py` | Both SimpleACKs (WRITE_ACCESS_DENIED), the list contents, the error code |
| AddListElement/RemoveListElement not enabled | `list_element_test.py` | All three list-element answers (Reject) |
