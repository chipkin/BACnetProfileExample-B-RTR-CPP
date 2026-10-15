#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""Device discovery across the router: a Who-Is from network 1 finds a device on network 2.

Starts the router (networks 1 and 2) and a Python-simulated Peer, device 389001,
that stands on network 2: besides its own socket it listens on network 2's
broadcast address (Network Port 2's UDP port), so it hears what the router
broadcasts there. Then, from a client on network 1:

  1. Control: a Who-Is broadcast on network 2 directly (not through the
     router) is answered by the Peer with I-Am(389001), so a failure below is
     the router's, not the Peer's or the broadcast capture's.
  2. Remote broadcast (cl. 6.3.2): Who-Is with DNET=2, DLEN=0, sent to the
     router's Network Port 1. The router must broadcast it on network 2 with no
     DNET and with SNET=1, SADR=<the client> (cl. 6.5.4); the Peer hears it and
     answers; the I-Am reaches the client from Network Port 1 with SNET=2 and
     SADR=<the Peer's address>.
  3. Global broadcast (cl. 6.3.2, DNET=0xFFFF): the same, except the router
     re-broadcasts it on network 2 still carrying DNET=0xFFFF.

Every re-broadcast here is a frame the stack originates with no destination
address and hands to common/'s send callback as a length-0 connection string
("broadcast on this data link"). common/ before 3.2.0 dropped those, and all of
checks 2 and 3 fail with it (TODO.md, CHANGELOG.md).

    python3 tests/broadcast_forwarding_test.py [--exe build/BACnetExampleBRTR] [--port 47880]

Linux/macOS: the Peer's broadcast socket and the capture share the router's
UDP port, which POSIX SO_REUSEADDR allows. Exit code 0 = every check passed.
"""
import sys
import time

import rtr_setup as setup
from rtr_setup import wiretest


def i_am_from_peer(frame):
    return (frame.pdu_type == wiretest.PDU_UNCONFIRMED_REQUEST and frame.service == wiretest.SERVICE_I_AM
            and wiretest.i_am_device_instance(frame.payload) == setup.PEER_DEVICE_INSTANCE)


def who_is_on_network_2(frame):
    return frame.pdu_type == wiretest.PDU_UNCONFIRMED_REQUEST and frame.service == wiretest.SERVICE_WHO_IS


def check_discovery(label, client, port_2_broadcasts, peer, dnet, expected_rebroadcast_dnet, args, client_mac):
    """Sends Who-Is with DNET=`dnet`, DLEN=0 to Network Port 1 and checks it is re-broadcast on
    network 2 (carrying DNET=`expected_rebroadcast_dnet`, SNET=1, SADR=the client) and that the
    Peer's I-Am comes back to the client through the router."""
    port_1 = args.port
    port_2_broadcasts.collect(0.2)
    port_2_broadcasts.frames.clear()
    client.frames.clear()
    heard_before = len(peer.frames())
    client.send(wiretest.bvlc(wiretest.npdu(wiretest.who_is(), dnet=dnet, dadr=b"")), port_1)

    rebroadcast = port_2_broadcasts.wait_for(who_is_on_network_2, 3)
    wiretest.record(f"{label}: the router re-broadcasts the Who-Is on Network Port 2", rebroadcast is not None,
                    rebroadcast.describe() if rebroadcast else "no Who-Is broadcast on network 2")
    if rebroadcast:
        wiretest.record("... from the router's Network Port 2", rebroadcast.source[1] == args.port + 1,
                        f"UDP {rebroadcast.source[1]}")
        wiretest.record(f"... with SNET=1, SADR = the client", rebroadcast.snet == setup.NETWORK_1
                        and rebroadcast.sadr == client_mac,
                        f"SNET={rebroadcast.snet} SADR={wiretest.mac_text(rebroadcast.sadr)}")
        wiretest.record(f"... and DNET={expected_rebroadcast_dnet}", rebroadcast.dnet == expected_rebroadcast_dnet,
                        f"DNET={rebroadcast.dnet}")

    answer = client.wait_for(i_am_from_peer, 3)
    heard = [frame for frame in peer.frames()[heard_before:] if who_is_on_network_2(frame)]
    wiretest.record(f"{label}: the Peer hears the Who-Is on network 2", bool(heard),
                    heard[0].describe() if heard else "nothing reached the Peer")
    wiretest.record(f"{label}: the Peer's I-Am(389001) reaches the client", answer is not None,
                    answer.describe() if answer else "no I-Am from the Peer")
    if answer:
        wiretest.record("... from the router's Network Port 1", answer.source[1] == port_1, f"UDP {answer.source[1]}")
        wiretest.record("... with SNET=2 and SADR = the Peer's address",
                        answer.snet == setup.NETWORK_2 and answer.sadr == peer.mac,
                        f"SNET={answer.snet} SADR={wiretest.mac_text(answer.sadr)}")


def main():
    args = setup.parser(__doc__).parse_args()
    port_1, port_2, peer_port = args.port, args.port + 1, args.port + 2

    broadcast_ip = setup.learn_broadcast_address(args)
    port_2_broadcasts = wiretest.broadcast_listener(broadcast_ip, port_2)
    peer = wiretest.SimulatedDevice(setup.PEER_DEVICE_INSTANCE, setup.PEER_NAME, port=peer_port,
                                    broadcast=(broadcast_ip, port_2))
    client = wiretest.Endpoint()
    # The control broadcasts on network 2 itself; a socket bound to 127.0.0.1 cannot send to the
    # interface's broadcast address, so this one is bound to every address.
    control_client = wiretest.Endpoint(bind_ip="0.0.0.0")
    router = None
    try:
        router = setup.start_router(args)
        time.sleep(1.0)  # let the start-up announcements go by

        # 1. Control: the Peer answers a Who-Is broadcast on network 2 without the router's help.
        control_client.send(wiretest.bvlc(wiretest.npdu(wiretest.who_is()), broadcast=True), port_2, ip=broadcast_ip)
        direct = control_client.wait_for(lambda frame: i_am_from_peer(frame) and frame.snet is None, 3)
        wiretest.record("control: the Peer answers a Who-Is broadcast on network 2 directly", direct is not None,
                        direct.describe() if direct else "no I-Am from the Peer")

        client_mac = wiretest.mac("127.0.0.1", client.port)
        # 2. Remote broadcast: DNET=2, DLEN=0. Re-broadcast on network 2 without a DNET.
        check_discovery("Who-Is DNET=2", client, port_2_broadcasts, peer, setup.NETWORK_2, None, args, client_mac)
        # 3. Global broadcast: DNET=0xFFFF. Re-broadcast on network 2 still carrying DNET=0xFFFF.
        check_discovery("Who-Is DNET=0xFFFF", client, port_2_broadcasts, peer, wiretest.GLOBAL_BROADCAST_NETWORK,
                        wiretest.GLOBAL_BROADCAST_NETWORK, args, client_mac)
    finally:
        client.close()
        control_client.close()
        port_2_broadcasts.close()
        peer.stop()
        if router:
            router.stop()
    if router and not all(wiretest.results.RESULTS):
        router.keep_log()
    return wiretest.summary()


if __name__ == "__main__":
    sys.exit(main())
