# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""What B-RTR's wire tests share: this router's numbers, and starting it.

The topology every test uses, all on one host:

    client socket (127.0.0.1, ephemeral UDP port)
        |  network 1
    router Network Port 1 "Vermilion"    UDP --port        (BACnetExampleBRTR)
    router Network Port 2 "Vermilion 2"  UDP --port + 1
        |  network 2
    simulated Peer, device 389001        UDP --port + 2    (wiretest.SimulatedDevice)

A BACnet/IP network is the devices sharing one UDP port on one subnet, so the Peer
on its own UDP port is reached through the router by its address (DADR =
127.0.0.1:<port + 2>), not by a network-2 broadcast.
"""
import argparse
import sys
import time
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY))

import wiretest  # noqa: E402  (the vendored harness at the repository root)

# Match main.cpp.
ROUTER_DEVICE_INSTANCE = 389018
NETWORK_1 = 1                    # NETWORK_NUMBER_PORT_1
NETWORK_2 = 2                    # NETWORK_NUMBER_PORT_2
DEMO_REMOTE_NETWORK = 3          # DEMO_REMOTE_NETWORK, one hop beyond port 2
GROUP_INSTANCE = 1               # GROUP_INSTANCE ("Olive")
NETWORK_NUMBER_QUALITY_CONFIGURED = 3

# The simulated device behind Network Port 2.
PEER_DEVICE_INSTANCE = 389001
PEER_NAME = "Simulated Peer 389001"


def parser(description):
    arguments = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    arguments.add_argument("--exe", default=str(wiretest.default_exe(REPOSITORY, "BACnetExampleBRTR")),
                           help="path to BACnetExampleBRTR (default: build/BACnetExampleBRTR)")
    arguments.add_argument("--port", type=int, default=47880,
                           help="router Network Port 1's UDP port; Network Port 2 is --port + 1 (default 47880)")
    return arguments


def start_router(args, label="router", options=()):
    """Start the router on --port / --port + 1, with `options` added to its command line."""
    return wiretest.start(args.exe, ["--port", args.port, "--port2", args.port + 1, *options], label)


def learn_broadcast_address(args):
    """The local broadcast address the router sends to, read from a short probe run's console."""
    probe = start_router(args, "router-probe")
    try:
        address = wiretest.broadcast_address(probe.output(), args.port)
    finally:
        probe.stop()
    if address is None:
        sys.exit("could not find the router's broadcast address in its console")
    time.sleep(0.5)
    return address
