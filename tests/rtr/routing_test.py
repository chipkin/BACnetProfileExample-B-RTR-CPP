#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../../LICENSE.
"""Forwarding: a ReadProperty crosses the router, and an unknown DNET is rejected.

Starts the router (BACnetExampleBRTR, networks 1 and 2) and a B-SS-CPP device
(389001) behind its Network Port 2, then, from a client on network 1:

  1. Control: the B-SS answers a ReadProperty sent to it DIRECTLY (no DNET), so
     a failure below is the router's, not a dead peer's.
  2. ReadProperty(Device 389001, Object_Name) addressed DNET=2, DADR=<the B-SS's
     MAC>, sent to the router's Network Port 1. The answer must be a ComplexACK
     that came back FROM the router's Network Port 1 with SNET=2 and SADR=<the
     B-SS's MAC> (cl. 6.5.4: the router adds SNET/SADR to a message from a
     directly connected network), carrying the B-SS's Object_Name and the request's invoke ID.
  3. ReadProperty addressed DNET=99 - a network the router has no route to. The
     answer must be Reject-Message-To-Network (cl. 6.4.4) with reason 1 (not
     directly connected / no router found) naming network 99, and the router
     must have searched for it first: a Who-Is-Router-To-Network(99) broadcast
     on Network Port 2, the port it did not arrive on (cl. 6.6.3.1, 6.6.3.2) -
     reported as a KNOWN GAP until common/ sends a broadcast the stack hands
     it with no connection string (TODO.md).

    python tests/rtr/routing_test.py --exe build/BACnetExampleBRTR \\
        --peer-exe ../BACnetProfileExample-B-SS-CPP/build/BACnetExampleBSS

Linux/macOS: check 3's broadcast capture shares the router's UDP port, which
POSIX SO_REUSEADDR allows (see rtr_wire.broadcast_listener). Exit code 0 =
every check passed.
"""
import argparse
import struct
import sys
import time

import rtr_wire as wire

UNKNOWN_NETWORK = 99
REJECT_REASON_NOT_CONNECTED = 1     # cl. 6.4.4 reason 1
PEER_NAME = "Chipkin Example B-SS"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    wire.add_common_arguments(parser)
    parser.add_argument("--peer-exe", required=True, help="path to B-SS-CPP's BACnetExampleBSS")
    args = parser.parse_args()
    port_1, port_2, peer_port = args.port, args.port + 1, args.port + 2
    peer_mac = wire.mac("127.0.0.1", peer_port)

    broadcast_ip = wire.learn_broadcast_address(args)
    port_2_broadcasts = wire.broadcast_listener(broadcast_ip, port_2)
    peer = wire.Program(args.peer_exe, ["--port", str(peer_port)], "b-ss")
    router = None
    client = wire.Endpoint()
    try:
        if not wire.record("the B-SS peer starts", peer.wait_ready(), f"UDP {peer_port}"):
            print(peer.output())
            return wire.summary()
        router = wire.start_router(args)
        time.sleep(1.0)  # let the start-up announcements go by

        # 1. Control: the peer answers when asked directly.
        client.send(wire.bvlc(wire.npdu(wire.read_property_request(
            1, wire.OBJECT_TYPE_DEVICE, wire.PEER_DEVICE_INSTANCE, wire.PROPERTY_OBJECT_NAME), expecting_reply=True)),
            peer_port)
        direct = client.wait_for(lambda frame: frame.invoke_id == 1, 3)
        name = wire.character_string(wire.read_property_value(direct.payload)) if direct and direct.pdu_type == wire.PDU_COMPLEX_ACK else None
        wire.record("control: the B-SS answers a direct ReadProperty(Object_Name)", name == PEER_NAME,
                    direct.describe() if direct else "no answer")

        # 2. Through the router: DNET=2, DADR=the peer's MAC, sent to Network Port 1.
        client.send(wire.bvlc(wire.npdu(wire.read_property_request(
            2, wire.OBJECT_TYPE_DEVICE, wire.PEER_DEVICE_INSTANCE, wire.PROPERTY_OBJECT_NAME),
            dnet=wire.NETWORK_2, dadr=peer_mac, expecting_reply=True)), port_1)
        routed = client.wait_for(lambda frame: frame.invoke_id == 2, 5)
        wire.record("a ReadProperty for DNET=2 gets an answer back through the router", routed is not None,
                    routed.describe() if routed else "no answer (not forwarded)")
        if routed:
            wire.record("... it is a ComplexACK", routed.pdu_type == wire.PDU_COMPLEX_ACK
                        and routed.service == wire.SERVICE_READ_PROPERTY, routed.payload[:3].hex())
            wire.record("... it came from the router's Network Port 1", routed.source[1] == port_1,
                        f"UDP {routed.source[1]}")
            wire.record("... with SNET=2", routed.snet == wire.NETWORK_2, f"SNET={routed.snet}")
            wire.record("... and SADR = the B-SS's MAC", routed.sadr == peer_mac, wire.mac_text(routed.sadr))
            value = wire.read_property_value(routed.payload) if routed.pdu_type == wire.PDU_COMPLEX_ACK else None
            routed_name = wire.character_string(value) if value is not None else None
            wire.record("... carrying the B-SS's Object_Name", routed_name == PEER_NAME, repr(routed_name))
        wire.record("the B-SS logged the request arriving from the router's Network Port 2",
                    f"from 127.0.0.1:{port_2} " in peer.output())

        # 3. Unknown DNET: searched for on the other port, then rejected.
        # A specific DADR, not DLEN=0: cl. 6.6.3.1's search-then-reject rule is for a
        # NON-broadcast DNET (a remote broadcast to an unknown network is cl. 6.3.2's case).
        client.send(wire.bvlc(wire.npdu(wire.read_property_request(
            3, wire.OBJECT_TYPE_DEVICE, wire.PEER_DEVICE_INSTANCE, wire.PROPERTY_OBJECT_NAME),
            dnet=UNKNOWN_NETWORK, dadr=wire.mac("127.0.0.1", peer_port), expecting_reply=True)), port_1)
        reject = client.wait_for(lambda frame: frame.network_message == wire.NL_REJECT_MESSAGE_TO_NETWORK, 15)
        wire.record("a ReadProperty for DNET=99 gets a Reject-Message-To-Network", reject is not None,
                    reject.describe() if reject else "none within 15 s")
        if reject:
            reason = reject.payload[0] if reject.payload else None
            rejected_network = struct.unpack(">H", reject.payload[1:3])[0] if len(reject.payload) >= 3 else None
            wire.record("... reason 1 (no route to the network)", reason == REJECT_REASON_NOT_CONNECTED, f"reason={reason}")
            wire.record("... naming network 99", rejected_network == UNKNOWN_NETWORK, f"DNET={rejected_network}")
            wire.record("... sent by the router's Network Port 1", reject.source[1] == port_1, f"UDP {reject.source[1]}")
        port_2_broadcasts.collect(0.2)
        search = [frame for frame in port_2_broadcasts.frames
                  if frame.network_message == wire.NL_WHO_IS_ROUTER_TO_NETWORK and frame.payload[:2] == struct.pack(">H", UNKNOWN_NETWORK)]
        wire.known_gap("... after searching for it: Who-Is-Router-To-Network(99) broadcast on Network Port 2", bool(search),
                       "the stack hands the search to common/'s send callback as a broadcast with no connection "
                       "string, which common/ 3.0.0 drops (TODO.md)")
    finally:
        client.close()
        port_2_broadcasts.close()
        if router:
            router.stop()
        peer.stop()
    if not all(wire.RESULTS):
        if router:
            router.keep_log()
        peer.keep_log()
    return wire.summary()


if __name__ == "__main__":
    sys.exit(main())
