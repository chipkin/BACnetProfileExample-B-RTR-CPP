#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""Each Network Port's view of the router: Routing_Table and Network-Number-Is.

Starts the router and, from a client on each of its networks in turn:

  1. Routing_Table (cl. 12.56.62: "the table of first hop routers to remote
     networks reachable through this port") is read from both Network Ports.
     Network Port 1 has no router beyond it, so its table is EMPTY - network 2
     is directly connected to the other port and network 3 lies beyond the
     other port. Network Port 2 lists exactly one entry: network 3, the
     AddRouterRoute network one hop beyond it, with an empty MAC address
     (main.cpp's demonstration route names no next-hop router) and status
     available. Neither table lists a directly connected network. The answer is
     the same whichever port the request arrives on.
  2. Network-Number-Is (cl. 6.4.20) heard on Network Port 2 is attributed to
     Network Port 2: a Network-Number-Is(2, configured) sent to that port is
     received (control: the router's console shows it arrive on Network Port 2)
     and does NOT draw the stack's "conflicts with locally configured number 1"
     warning, which it logs when it resolves the ingress to the wrong port.

    python3 tests/routing_table_test.py [--exe build/BACnetExampleBRTR] [--port 47880]

Runs on Windows, Linux and macOS (no broadcast capture). Exit code 0 = every check passed.
"""
import struct
import sys
import time

import rtr_setup as setup
from rtr_setup import wiretest

PROPERTY_ROUTING_TABLE = 428               # cl. 12.56.62
ROUTER_ENTRY_STATUS_AVAILABLE = 0          # BACnetRouterEntry status (cl. 21)
NETWORK_NUMBER_QUALITY_CONFIGURED = setup.NETWORK_NUMBER_QUALITY_CONFIGURED
CONFLICT_WARNING = "conflicts with locally configured number"


def router_entries(octets):
    """BACnetLIST of BACnetRouterEntry -> [(network number, MAC octets, status)].
    BACnetRouterEntry ::= SEQUENCE { network-number [0] Unsigned16, mac-address [1] OctetString,
    status [2] ENUMERATED, performance-index [3] Unsigned8 OPTIONAL }."""
    entries = []
    position = 0
    current = {}
    while position < len(octets):
        number, is_context, kind, body, position = wiretest.codec.read_tag(octets, position)
        if not is_context or kind != "value":
            raise ValueError(f"unexpected tag {number} ({kind}) at octet {position}")
        if number == 0 and current:
            entries.append(current)
            current = {}
        current[number] = body
    if current:
        entries.append(current)
    return [(int.from_bytes(entry.get(0, b""), "big"), entry.get(1), int.from_bytes(entry.get(2, b""), "big"))
            for entry in entries]


def read_routing_table(client, router_port, network_port_instance):
    answer = client.read_property(router_port, wiretest.OBJECT_TYPE_NETWORK_PORT, network_port_instance,
                                  PROPERTY_ROUTING_TABLE)
    if not answer.ok or answer.value_octets is None:
        return None, answer.describe()
    try:
        return router_entries(answer.value_octets), answer.value_octets.hex() or "(empty list)"
    except (ValueError, IndexError) as problem:
        return None, f"undecodable {answer.value_octets.hex()}: {problem}"


def main():
    args = setup.parser(__doc__).parse_args()
    port_1, port_2 = args.port, args.port + 1

    client = wiretest.Client(retries=2)
    router = None
    try:
        router = setup.start_router(args)

        # 1. Routing_Table, read through each port.
        for ingress_label, ingress_port in (("network 1", port_1), ("network 2", port_2)):
            entries, detail = read_routing_table(client, ingress_port, 1)
            wiretest.record(f"Network Port 1 Routing_Table, read from {ingress_label}: empty (no router beyond port 1)",
                            entries == [], detail)
            entries, detail = read_routing_table(client, ingress_port, 2)
            wiretest.record(f"Network Port 2 Routing_Table, read from {ingress_label}: "
                            f"one entry, network {setup.DEMO_REMOTE_NETWORK}",
                            entries is not None and [entry[0] for entry in entries] == [setup.DEMO_REMOTE_NETWORK],
                            detail)
            if entries:
                network, mac_address, status = entries[0]
                wiretest.record("... with an empty MAC address (the demonstration route names no next-hop router) "
                                "and status available",
                                mac_address == b"" and status == ROUTER_ENTRY_STATUS_AVAILABLE,
                                f"mac={mac_address!r} status={status}")

        # 2. Network-Number-Is(2) arriving on Network Port 2.
        client.send(wiretest.bvlc(wiretest.npdu(struct.pack(">HB", setup.NETWORK_2, NETWORK_NUMBER_QUALITY_CONFIGURED),
                                                network_message=wiretest.NL_NETWORK_NUMBER_IS), broadcast=True), port_2)
        time.sleep(1.0)
        console = router.output()
        heard = [line for line in console.splitlines()
                 if "(Network Port 2)" in line and line.startswith("RX") and "Network-Number-Is" in line]
        wiretest.record("control: the router receives Network-Number-Is on Network Port 2", bool(heard),
                        heard[0].strip() if heard else "no RX line in the router's console")
        conflicts = [line.strip() for line in console.splitlines() if CONFLICT_WARNING in line]
        wiretest.record("... and attributes it to Network Port 2 (no 'conflicts with locally configured number' warning)",
                        not conflicts, conflicts[0] if conflicts else "")
    finally:
        client.close()
        if router:
            router.stop()
    if router and not all(wiretest.results.RESULTS):
        router.keep_log()
    return wiretest.summary()


if __name__ == "__main__":
    sys.exit(main())
