#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""Router discovery (NM-RC-B): the start-up announcements and Who-Is-Router-To-Network.

Listens on both of the router's ports BEFORE starting it, then checks:

  1. Start-up: an I-Am-Router-To-Network broadcast on EACH port. On Network
     Port 1 it lists network 2 and network 3 (the AddRouterRoute network one hop
     beyond port 2); on Network Port 2 it lists network 1. Neither lists the
     network it is broadcast on (cl. 6.6.2: "except the networks reachable via
     the network on which the broadcast is being made"). Each port also
     broadcasts Network-Number-Is with its own network number (cl. 6.4.20).
     And each Network Port reads back its own Network_Number (1 and 2), quality
     configured - the per-port number the stack uses to give each port its own
     BACnet/IP datalink.
  2. Who-Is-Router-To-Network with no DNET (cl. 6.4.1), sent from a client on
     network 1 to Network Port 1: the I-Am-Router-To-Network that answers lists
     networks 2 and 3 and NOT network 1, the network the query arrived on
     (cl. 6.6.3.2). That it is sent with a broadcast MAC address (cl. 6.4.2:
     "always be transmitted with a broadcast MAC address") is reported as a
     KNOWN GAP: the stack answers unicast (TODO.md).
  3. The same query sent to Network Port 2 lists network 1 and NOT network 2
     or network 3 (both are reached through port 2 itself).

    python3 tests/router_discovery_test.py [--exe build/BACnetExampleBRTR] [--port 47880]

Linux/macOS (broadcast capture on the router's own UDP ports - see
wiretest.broadcast_listener). Exit code 0 = every check passed.
"""
import struct
import sys
import time

import rtr_setup as setup
from rtr_setup import wiretest

PROPERTY_NETWORK_NUMBER = wiretest.PROPERTY_NETWORK_NUMBER
PROPERTY_NETWORK_NUMBER_QUALITY = wiretest.PROPERTY_NETWORK_NUMBER_QUALITY


def announced(frames, message):
    return [frame for frame in frames if frame.ok and frame.network_message == message]


def check_announcement(label, frames, expected, excluded):
    i_am = announced(frames, wiretest.NL_I_AM_ROUTER_TO_NETWORK)
    wiretest.record(f"start-up: I-Am-Router-To-Network broadcast on {label}", bool(i_am),
                f"{len(frames)} broadcasts seen" if not i_am else i_am[0].describe())
    if i_am:
        networks = set(i_am[0].networks())
        wiretest.record(f"... lists networks {sorted(expected)}", expected <= networks, f"lists {sorted(networks)}")
        wiretest.record(f"... and not {sorted(excluded)}", not (networks & excluded), f"lists {sorted(networks)}")


def ask(client, router_port, broadcast_listener):
    """Who-Is-Router-To-Network (no DNET), sent unicast to one router port (cl. 6.6.3.2: it "may
    be directed to a specific router"). Returns (answer, was_broadcast): the I-Am-Router-To-Network
    that answers, whether it was broadcast on that port's network or sent back unicast."""
    broadcast_listener.frames.clear()
    client.frames.clear()
    client.send(wiretest.bvlc(wiretest.npdu(b"", network_message=wiretest.NL_WHO_IS_ROUTER_TO_NETWORK)), router_port)
    is_answer = lambda frame: frame.network_message == wiretest.NL_I_AM_ROUTER_TO_NETWORK
    unicast = client.wait_for(is_answer, 2)
    broadcast = broadcast_listener.wait_for(is_answer, 0.5)
    return (broadcast or unicast), broadcast is not None


def check_answer(label, asked, expected, excluded):
    answer, was_broadcast = asked
    wiretest.record(f"Who-Is-Router-To-Network to {label} is answered with I-Am-Router-To-Network", answer is not None,
                answer.describe() if answer else "no answer")
    if answer:
        networks = set(answer.networks())
        wiretest.record(f"... lists networks {sorted(expected)}", expected <= networks, f"lists {sorted(networks)}")
        wiretest.record(f"... and excludes the ingress side {sorted(excluded)}", not (networks & excluded),
                    f"lists {sorted(networks)}")
        wiretest.known_gap("... sent with a broadcast MAC address (cl. 6.4.2)", was_broadcast,
                       "the stack sends it unicast, to the requester's address (TODO.md)")


def main():
    args = setup.parser(__doc__).parse_args()
    port_1, port_2 = args.port, args.port + 1

    broadcast_ip = setup.learn_broadcast_address(args)
    port_1_broadcasts = wiretest.broadcast_listener(broadcast_ip, port_1)
    port_2_broadcasts = wiretest.broadcast_listener(broadcast_ip, port_2)
    client = wiretest.Endpoint()
    router = None
    try:
        router = setup.start_router(args)
        port_1_broadcasts.collect(1.0)
        port_2_broadcasts.collect(0.2)

        # 1. Start-up announcements.
        check_announcement("Network Port 1", port_1_broadcasts.frames,
                           {setup.NETWORK_2, setup.DEMO_REMOTE_NETWORK}, {setup.NETWORK_1})
        check_announcement("Network Port 2", port_2_broadcasts.frames,
                           {setup.NETWORK_1}, {setup.NETWORK_2, setup.DEMO_REMOTE_NETWORK})
        for label, frames, number in (("Network Port 1", port_1_broadcasts.frames, setup.NETWORK_1),
                                      ("Network Port 2", port_2_broadcasts.frames, setup.NETWORK_2)):
            number_is = announced(frames, wiretest.NL_NETWORK_NUMBER_IS)
            found = [struct.unpack(">H", frame.payload[:2])[0] for frame in number_is if len(frame.payload) >= 2]
            wiretest.record(f"start-up: Network-Number-Is({number}) broadcast on {label}", number in found,
                        f"saw {found}")

        # Each Network Port carries its own network number (Network_Number, cl. 12.56.13; Network_Number_Quality, cl. 12.56.14), configured.
        # Read through the port itself, so a client on either network sees its own network's number.
        for instance, port, number in ((1, port_1, setup.NETWORK_1), (2, port_2, setup.NETWORK_2)):
            readings = {}
            for invoke_id, property_identifier in ((10 + instance, PROPERTY_NETWORK_NUMBER),
                                                   (20 + instance, PROPERTY_NETWORK_NUMBER_QUALITY)):
                client.send(wiretest.bvlc(wiretest.npdu(wiretest.read_property_request(
                    invoke_id, wiretest.OBJECT_TYPE_NETWORK_PORT, instance, property_identifier), expecting_reply=True)), port)
                answer = client.wait_for(lambda frame, wanted=invoke_id: frame.invoke_id == wanted, 3)
                value = wiretest.read_property_value(answer.payload) if answer and answer.pdu_type == wiretest.PDU_COMPLEX_ACK else None
                readings[property_identifier] = value[1:] if value else None
            wiretest.record(f"Network Port {instance}: Network_Number = {number}, Network_Number_Quality = configured",
                        readings[PROPERTY_NETWORK_NUMBER] == struct.pack(">H", number).lstrip(b"\x00")
                        and readings[PROPERTY_NETWORK_NUMBER_QUALITY] == bytes([setup.NETWORK_NUMBER_QUALITY_CONFIGURED]),
                        f"Network_Number={readings[PROPERTY_NETWORK_NUMBER]!r} quality={readings[PROPERTY_NETWORK_NUMBER_QUALITY]!r}")

        # 2 and 3. Who-Is-Router-To-Network on each side.
        check_answer("Network Port 1 (network 1)", ask(client, port_1, port_1_broadcasts),
                     {setup.NETWORK_2, setup.DEMO_REMOTE_NETWORK}, {setup.NETWORK_1})
        check_answer("Network Port 2 (network 2)", ask(client, port_2, port_2_broadcasts),
                     {setup.NETWORK_1}, {setup.NETWORK_2, setup.DEMO_REMOTE_NETWORK})
    finally:
        client.close()
        port_1_broadcasts.close()
        port_2_broadcasts.close()
        if router:
            router.stop()
    if router and not all(wiretest.results.RESULTS):
        router.keep_log()
    return wiretest.summary()


if __name__ == "__main__":
    sys.exit(main())
