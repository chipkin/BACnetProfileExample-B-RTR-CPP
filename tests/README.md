# B-RTR Wire Tests

Tests that drive the running router over BACnet/IP from outside it and fail
when what a router is for - forwarding between networks - is removed. They put
hand-built frames on the wire and check the octets that come back. They are
written against the series' shared harness in [`../wiretest/`](../wiretest/README.md)
(vendored, like `common/`); everything specific to this router is here.
Python 3 standard library only - nothing to `pip install`.

## Running

Build the router (README "Build"), then from the repository root:

```bash
python3 tests/run_wire_tests.py --exe build/BACnetExampleBRTR
```

It runs the eight scripts below one after another and ends with
`ALL WIRE TESTS PASSED` (exit 0) or the scripts that failed. Each script also
runs on its own with the same `--exe` / `--port` options. `--port` (default
47880) moves the whole set of UDP ports.

**Linux/macOS.** Several checks capture what the router *broadcasts*, with a
second socket on the router's own UDP port (and the Peer in
`broadcast_forwarding_test.py` listens the same way). POSIX `SO_REUSEADDR` allows that; on
Windows `common/` binds with `SO_EXCLUSIVEADDRUSE` on purpose, which refuses it, so
`routing_test.py`, `router_discovery_test.py` and `broadcast_forwarding_test.py` cannot
run there: on Windows `run_wire_tests.py` reports them as `SKIP` and ends with
`ALL WIRE TESTS PASSED (3 skipped on this platform)`. `discovery_test.py`,
`configuration_test.py`, `routing_table_test.py`, `list_element_test.py` and
`dcc_test.py` run on Windows too.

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

The **Peer** is the BACnet device on network 2 that the router forwards to.
It is Python (`wiretest.SimulatedDevice`), never another example's
binary. A BACnet/IP network is the devices sharing one UDP port on one subnet,
so the Peer on its own UDP port is reached through the router by its address
(`DADR` = `127.0.0.1:<port + 2>`), not by a network-2 broadcast.

## `discovery_test.py` - discovery, the way a client does it

The discovery Wire Test every example in this series runs. The
router is started as the other scripts start it (Network Port 1 on `--port`,
Network Port 2 on `--port` + 1) and asked on Network Port 1: a unicast Who-Is
gets the I-Am of Device 389018 (sent once more, with a visible `[RETRY]` line,
if no I-Am comes back in 3 s - Who-Is is unconfirmed and the router's socket can
drop a datagram on Windows); Device `Object_List` names exactly the ten objects
`main.cpp` creates, both Network Ports and the Group included (the control);
then every property in every object's `Property_List`, plus the four
cl. 12.1.1.4.1 leaves out, reads as a value. `IP_DNS_Server`, `FD_BBMD_Address`
and `FD_Subscription_Lifetime` are checked by name on both Network Ports.
Only the router's own device is walked; the Peer
behind Network Port 2 is a different device.

## `configuration_test.py` - the Device's identity is configurable at start-up

Runs on Windows as well (no broadcast capture). Cl. 12.1.1.3 and 12.1.1.4
require the Device's Object_Identifier and Object_Name to be configurable
(Object_Name must be unique across the internetwork). The router is started
several times over, Network Port 1 on `--port` and Network Port 2 on
`--port` + 1, and asked on Network Port 1:

1. **No options** (the control): Device 389018 answers Who-Is, and its
   Object_Name is the default `Chipkin Example B-RTR`.
2. **`--deviceID 389918 --deviceName "Chipkin Example B-RTR Unit 2"`**: Who-Is,
   ReadProperty, the ready line and a Who-Has by name all see the configured
   instance and name; 389018 answers OBJECT / UNKNOWN_OBJECT. A WriteProperty of
   the Device's Object_Name is refused and the name is unchanged: it changes only
   at start-up.
3. **Limits**: an empty or a 256-byte `--deviceName` prints a warning and keeps
   the default; a 255-byte one is served whole.
4. **`--help`** lists `--port`, `--port2`, `--deviceID`, `--deviceName`,
   `--dcc-password` and `--xml`; `--xml` prints each frame as an XML block.

## `routing_test.py` - forwarding (NM-RC-B)

- **Control:** the Peer answers a ReadProperty sent to it directly, so a
  failure below is the router's.
- **Forwarding:** ReadProperty(Device 389001, Object_Name) sent to Network Port
  1 with DNET = 2, DADR = the Peer's address. The Peer receives it from Network
  Port 2 with SNET = 1; the answer is a ComplexACK from Network Port 1 with
  SNET = 2 and SADR = the Peer's address, carrying the Peer's name.
- **Unreachable network:** the same request for DNET = 99 gets a
  Reject-Message-To-Network, reason 1, network 99, from Network Port 1.
- **The search before it:** a Who-Is-Router-To-Network(99) broadcast on
  Network Port 2 (cl. 6.6.3.1, 6.6.3.2).

## `router_discovery_test.py` - router discovery (NM-RC-B)

- **Start-up:** I-Am-Router-To-Network broadcast on each port - networks 2 and
  3 on Network Port 1, network 1 on Network Port 2, never the network it is
  broadcast on - and Network-Number-Is(1) / (2) on the matching port.
- **Network_Number:** Network Port 1 reads 1, Network Port 2 reads 2, both
  `configured`.
- **Who-Is-Router-To-Network** (no DNET) to each port is answered with an
  I-Am-Router-To-Network that excludes the networks reached through that port.
- On each port that answer is sent with a broadcast MAC address (cl. 6.4.2;
  checked on Linux, where the test can listen for broadcasts).

## `broadcast_forwarding_test.py` - discovery across the router

Here the Peer also listens on network 2's broadcast address (Network Port 2's
UDP port, `wiretest.SimulatedDevice(..., broadcast=...)`), so it hears what the
router broadcasts on network 2.

- **Control:** a Who-Is broadcast on network 2 directly is answered by the
  Peer with I-Am(389001), so a failure below is the router's.
- **Remote broadcast** (cl. 6.3.2): Who-Is with DNET = 2, DLEN = 0, sent to
  Network Port 1, is broadcast by Network Port 2 with no DNET and SNET = 1 /
  SADR = the client; the Peer hears it, and its I-Am reaches the client from
  Network Port 1 with SNET = 2 / SADR = the Peer's address.
- **Global broadcast** (cl. 6.3.2, 6.5.4): the same for DNET = 0xFFFF, which
  the router re-broadcasts on network 2 still carrying DNET = 0xFFFF.

## `routing_table_test.py` - each port's own view

Runs on Windows as well (no broadcast capture).

- **Routing_Table** (cl. 12.56.62, "the table of first hop routers to remote
  networks reachable through this port"), read from both Network Ports through
  each port: Network Port 1 is an empty list; Network Port 2 is exactly one
  entry, network 3, with an empty MAC address (the demonstration route names no
  next-hop router) and status available. The stack keeps the table; `main.cpp`
  only configures the routes.
- **Network-Number-Is** (cl. 6.4.20) sent to Network Port 2 is received there
  (control: the router's console shows the RX on Network Port 2) and is
  attributed to it: no `conflicts with locally configured number 1` warning,
  which the stack logs when it resolves the ingress to Network Port 1.

## `list_element_test.py` - DM-LM-B

On Group 1 "Olive": `List_Of_Group_Members` starts as [Analog Input 1:
Present_Value] and `Present_Value` reads Analog Input 1's 21.5 through it;
AddListElement of Multi-State Input 1 gets a SimpleACK and the list grows;
RemoveListElement of it gets a SimpleACK and the list shrinks back;
RemoveListElement of an element that is not there gets an Error, SERVICES /
LIST_ELEMENT_NOT_FOUND, and leaves the list alone.

## `dcc_test.py` - DeviceCommunicationControl, with a password (DM-DCC-B, an extra)

B-RTR does not require DM-DCC-B; the example carries it as an extra (`main.cpp`
section 6). The test asks the router's own Device on Network Port 1 and checks
what a management station sees.

1. Started with `--dcc-password olive`: the console says a password is required,
   and does not print it.
2. **When it fails:** DISABLE_INITIATION with a wrong password, and with none ->
   Error SECURITY / PASSWORD_FAILURE (4/26) (cl. 16.1.1.3.1); the deprecated
   DISABLE with the right password -> Error SERVICES / SERVICE_REQUEST_DENIED
   (5/29). The router still answers a ReadProperty.
3. **DISABLE_INITIATION** with the right password -> SimpleACK, and the console
   shows it; a ReadProperty and a Who-Is are still answered (cl. 16.1.2).
4. **ENABLE** with the right password -> SimpleACK; the router answers.
5. Started without `--dcc-password`: ENABLE with no password -> SimpleACK.

Mutation (2026-12-05, Windows): with the DeviceCommunicationControl service not
enabled, the DISABLE, DISABLE_INITIATION and ENABLE requests get Reject
UNRECOGNIZED_SERVICE (9) and their checks and the console checks fail (5/13).
The wrong- and no-password checks still pass: with the service not enabled,
the stack still answers a wrong or missing password with PASSWORD_FAILURE.

## Each check fails without its feature

Run 2026-10-14 against stack `6.x` @ `e6de4ffd` (the `common/` 3.0.0 rows on WSL Ubuntu 22.04, `common/` 3.2.0 / `wiretest/` 0.2.0 scripts):

| Without | Script | Result |
|---|---|---|
| The whole change: this repository's `main` (stack `abd4cee1`, no Group) | `routing_test.py` | 3/9 - the router answers the DNET = 2 request itself (Error, unknown-object): not a ComplexACK, no SNET/SADR, nothing reaches the Peer; no Reject for DNET = 99 |
| | `router_discovery_test.py` | 7/12 - start-up lists networks 1 and 2 on both ports; Who-Is-Router-To-Network unanswered on both ports |
| | `list_element_test.py` | 0/9 - no Group object; AddListElement/RemoveListElement rejected |
| Network Port 2 created with network 1's number | `routing_test.py` | Not forwarded; nothing reaches the Peer |
| | `router_discovery_test.py` | Network Port 2 reads Network_Number 1; Who-Is-Router-To-Network on port 2 unanswered |
| `common/` 3.0.0 (drops a frame the stack sends with no connection string), with this `main.cpp`, which leaves the start-up I-Am-Router-To-Network to the stack | `router_discovery_test.py` | 10/12 - no start-up I-Am-Router-To-Network on either port |
| | `routing_test.py` | 12/13 - no Who-Is-Router-To-Network(99) search on Network Port 2 |
| | `broadcast_forwarding_test.py` | 1/7 - only the control passes: neither Who-Is is re-broadcast on network 2, the Peer hears nothing, no I-Am reaches the client |
| Network-Number-Is not sent on port 1 | `router_discovery_test.py` | Network-Number-Is(1) |
| Stack's Who-Is-Router-To-Network answer not excluding the ingress port | `router_discovery_test.py` | Both "excludes the ingress side" checks |
| `List_Of_Group_Members` not made writable | `list_element_test.py` | Both SimpleACKs (WRITE_ACCESS_DENIED), the list contents, the error code |
| AddListElement/RemoveListElement not enabled | `list_element_test.py` | All three list-element answers (Reject) |

Run 2026-10-15 against stack `6.x` @ `64b2cfac` (Windows, STATIC build; `common/` 3.3.0, `wiretest/` 0.5.0):

| Without | Script | Result |
|---|---|---|
| Stack #2511 and #3815: the example as it was at stack `6.x` @ `abd4cee1` (v1.0.2, `build/` of `main`) | `routing_table_test.py` | 1/6 - Routing_Table unknown-property on both ports; the stack logs `received configured number 2 conflicts with locally configured number 1` (only the control passes) |
| The demonstration route configured through router port 1 instead of 2 | `routing_table_test.py` | 2/6 - Network Port 1 lists network 3, Network Port 2 is empty |
| The demonstration route given a next-hop MAC address | `routing_table_test.py` | 6/8 - both MAC-address checks |
| `Routing_Table` disabled with `SetPropertyEnabled(..., false)` in `main.cpp` | `routing_table_test.py` | 8/8 - no effect: the stack re-enables it every Tick while routing is on, which is why `main.cpp` does not touch it |
