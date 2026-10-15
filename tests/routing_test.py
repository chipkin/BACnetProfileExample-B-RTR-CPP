#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""Forwarding: a ReadProperty crosses the router, and an unknown DNET is rejected.

Starts the router (networks 1 and 2) and a Python-simulated Peer, device 389001,
behind its Network Port 2, then, from a client on network 1:

  1. Control: the Peer answers a ReadProperty sent to it DIRECTLY (no DNET), so a
     failure below is the router's, not the Peer's.
  2. ReadProperty(Device 389001, Object_Name) addressed DNET=2, DADR=<the Peer's
     address>, sent to the router's Network Port 1. The answer must be a
     ComplexACK from Network Port 1 with SNET=2 and SADR=<the Peer's address>
     (cl. 6.5.4: the router adds SNET/SADR to a message from a directly
     connected network), carrying the Peer's Object_Name. The Peer must have
     received the request from the router's Network Port 2, with SNET=1.
  3. ReadProperty addressed DNET=99 - a network the router has no route to. The
     answer must be Reject-Message-To-Network (cl. 6.4.4) with reason 1 naming
     network 99. Before rejecting, the router must search for network 99 with
     a Who-Is-Router-To-Network broadcast on Network Port 2 (cl. 6.6.3.1,
     6.6.3.2) - a broadcast the stack hands common/ with no connection string,
     which common/ before 3.2.0 dropped.

    python3 tests/routing_test.py [--exe build/BACnetExampleBRTR] [--port 47880]

Linux/macOS: check 3's broadcast capture shares the router's UDP port, which
POSIX SO_REUSEADDR allows. Exit code 0 = every check passed.
"""
import struct
import sys
import time

import rtr_setup as setup
from rtr_setup import wiretest

UNKNOWN_NETWORK = 99
REJECT_REASON_NOT_CONNECTED = 1     # cl. 6.4.4 reason 1


def main():
    args = setup.parser(__doc__).parse_args()
    port_1, port_2, peer_port = args.port, args.port + 1, args.port + 2

    broadcast_ip = setup.learn_broadcast_address(args)
    port_2_broadcasts = wiretest.broadcast_listener(broadcast_ip, port_2)
    peer = wiretest.SimulatedDevice(setup.PEER_DEVICE_INSTANCE, setup.PEER_NAME, port=peer_port)
    client = wiretest.Endpoint()
    router = None
    try:
        router = setup.start_router(args)
        time.sleep(1.0)  # let the start-up announcements go by

        # 1. Control: the Peer answers when asked directly.
        client.send(wiretest.bvlc(wiretest.npdu(wiretest.read_property_request(
            1, wiretest.OBJECT_TYPE_DEVICE, setup.PEER_DEVICE_INSTANCE, wiretest.PROPERTY_OBJECT_NAME),
            expecting_reply=True)), peer_port)
        direct = client.wait_for(lambda frame: frame.invoke_id == 1, 3)
        name = (wiretest.character_string(wiretest.read_property_value(direct.payload))
                if direct and direct.pdu_type == wiretest.PDU_COMPLEX_ACK else None)
        wiretest.record("control: the Peer answers a direct ReadProperty(Object_Name)", name == setup.PEER_NAME,
                        direct.describe() if direct else "no answer")

        # 2. Through the router: DNET=2, DADR=the Peer's address, sent to Network Port 1.
        client.send(wiretest.bvlc(wiretest.npdu(wiretest.read_property_request(
            2, wiretest.OBJECT_TYPE_DEVICE, setup.PEER_DEVICE_INSTANCE, wiretest.PROPERTY_OBJECT_NAME),
            dnet=setup.NETWORK_2, dadr=peer.mac, expecting_reply=True)), port_1)
        routed = client.wait_for(lambda frame: frame.invoke_id == 2, 5)
        wiretest.record("a ReadProperty for DNET=2 gets an answer back through the router", routed is not None,
                        routed.describe() if routed else "no answer (not forwarded)")
        if routed:
            wiretest.record("... it is a ComplexACK", routed.pdu_type == wiretest.PDU_COMPLEX_ACK
                            and routed.service == wiretest.SERVICE_READ_PROPERTY, routed.payload[:3].hex())
            wiretest.record("... it came from the router's Network Port 1", routed.source[1] == port_1,
                            f"UDP {routed.source[1]}")
            wiretest.record("... with SNET=2", routed.snet == setup.NETWORK_2, f"SNET={routed.snet}")
            wiretest.record("... and SADR = the Peer's address", routed.sadr == peer.mac, wiretest.mac_text(routed.sadr))
            value = wiretest.read_property_value(routed.payload) if routed.pdu_type == wiretest.PDU_COMPLEX_ACK else None
            routed_name = wiretest.character_string(value) if value is not None else None
            wiretest.record("... carrying the Peer's Object_Name", routed_name == setup.PEER_NAME, repr(routed_name))
        relayed = [frame for frame in peer.frames() if frame.invoke_id == 2]
        wiretest.record("the Peer received the request from the router's Network Port 2, with SNET=1",
                        bool(relayed) and relayed[0].source[1] == port_2 and relayed[0].snet == setup.NETWORK_1,
                        relayed[0].describe() if relayed else "nothing reached the Peer")

        # 3. Unknown DNET: searched for on the other port, then rejected. A specific DADR, not
        # DLEN=0: cl. 6.6.3.1's search-then-reject rule is for a NON-broadcast DNET.
        port_2_broadcasts.collect(0.2)
        port_2_broadcasts.frames.clear()
        client.send(wiretest.bvlc(wiretest.npdu(wiretest.read_property_request(
            3, wiretest.OBJECT_TYPE_DEVICE, setup.PEER_DEVICE_INSTANCE, wiretest.PROPERTY_OBJECT_NAME),
            dnet=UNKNOWN_NETWORK, dadr=peer.mac, expecting_reply=True)), port_1)
        reject = client.wait_for(lambda frame: frame.network_message == wiretest.NL_REJECT_MESSAGE_TO_NETWORK, 15)
        wiretest.record("a ReadProperty for DNET=99 gets a Reject-Message-To-Network", reject is not None,
                        reject.describe() if reject else "none within 15 s")
        if reject:
            reason = reject.payload[0] if reject.payload else None
            rejected_network = struct.unpack(">H", reject.payload[1:3])[0] if len(reject.payload) >= 3 else None
            wiretest.record("... reason 1 (no route to the network)", reason == REJECT_REASON_NOT_CONNECTED,
                            f"reason={reason}")
            wiretest.record("... naming network 99", rejected_network == UNKNOWN_NETWORK, f"DNET={rejected_network}")
            wiretest.record("... sent by the router's Network Port 1", reject.source[1] == port_1,
                            f"UDP {reject.source[1]}")
        port_2_broadcasts.collect(0.2)
        search = [frame for frame in port_2_broadcasts.frames
                  if frame.network_message == wiretest.NL_WHO_IS_ROUTER_TO_NETWORK
                  and frame.payload[:2] == struct.pack(">H", UNKNOWN_NETWORK)]
        # The stack hands this search to common/'s send callback with no connection string
        # ("broadcast on this data link"); common/ before 3.2.0 dropped it.
        wiretest.record("... after searching for it: Who-Is-Router-To-Network(99) broadcast on Network Port 2",
                        bool(search), search[0].describe() if search else
                        f"{len(port_2_broadcasts.frames)} broadcasts on network 2, none a search for network 99")
    finally:
        client.close()
        port_2_broadcasts.close()
        peer.stop()
        if router:
            router.stop()
    if router and not all(wiretest.results.RESULTS):
        router.keep_log()
    return wiretest.summary()


if __name__ == "__main__":
    sys.exit(main())
