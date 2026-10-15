#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../../LICENSE.
"""Shared helpers for the B-RTR wire-level tests.

Everything here builds and parses BACnet/IP frames by hand (Annex J BVLC,
clause 6 NPDU, clause 20 APDU), so a test says exactly which octets go on the
wire and which come back - no BACnet library sits between the test and the
router.

The topology every test uses, all on one host:

    client socket (127.0.0.1, ephemeral UDP port)
        |  network 1
        v
    router Network Port 1 "Vermilion"    UDP port P      (BACnetExampleBRTR)
    router Network Port 2 "Vermilion 2"  UDP port P + 1
        |  network 2
        v
    B-SS-CPP device 389001               UDP port P + 2  (BACnetExampleBSS)

A BACnet/IP network is "every device sharing one UDP port on one subnet", so
the B-SS on its own UDP port is reached through the router by its MAC
(DADR = 127.0.0.1 : P+2) rather than by a network-2 broadcast. Broadcasts the
router sends on a port are captured with a listener bound to that port
(SO_REUSEADDR, which the router's own socket also sets on Linux/macOS).
"""
import os
import re
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# Defaults match main.cpp.
ROUTER_DEVICE_INSTANCE = 389018
PEER_DEVICE_INSTANCE = 389001          # B-SS-CPP's default
NETWORK_1 = 1                           # NETWORK_NUMBER_PORT_1
NETWORK_2 = 2                           # NETWORK_NUMBER_PORT_2
DEMO_REMOTE_NETWORK = 3                 # DEMO_REMOTE_NETWORK (AddRouterRoute via port 2)
GROUP_INSTANCE = 1                      # GROUP_INSTANCE

# BACnet numbers (ANSI/ASHRAE 135-2024).
BVLC_TYPE = 0x81
BVLC_ORIGINAL_UNICAST = 0x0A
BVLC_ORIGINAL_BROADCAST = 0x0B
BVLC_FORWARDED_NPDU = 0x04

NL_WHO_IS_ROUTER_TO_NETWORK = 0x00
NL_I_AM_ROUTER_TO_NETWORK = 0x01
NL_REJECT_MESSAGE_TO_NETWORK = 0x03
NL_NETWORK_NUMBER_IS = 0x13

PDU_CONFIRMED_REQUEST = 0x0
PDU_SIMPLE_ACK = 0x2
PDU_COMPLEX_ACK = 0x3
PDU_ERROR = 0x5
PDU_REJECT = 0x6
PDU_ABORT = 0x7

SERVICE_ADD_LIST_ELEMENT = 8
SERVICE_REMOVE_LIST_ELEMENT = 9
SERVICE_READ_PROPERTY = 12

OBJECT_TYPE_ANALOG_INPUT = 0
OBJECT_TYPE_BINARY_INPUT = 3
OBJECT_TYPE_DEVICE = 8
OBJECT_TYPE_GROUP = 11
OBJECT_TYPE_MULTI_STATE_INPUT = 13

PROPERTY_LIST_OF_GROUP_MEMBERS = 53
PROPERTY_OBJECT_NAME = 77
PROPERTY_PRESENT_VALUE = 85

RESULTS = []


def record(name, ok, detail=""):
    ok = bool(ok)
    RESULTS.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""), flush=True)
    return ok


GAPS = []


def known_gap(name, ok, cause):
    """A spec requirement this example cannot meet yet because of a defect OUTSIDE it (the stack or
    common/), named by `cause`. Reported on every run but not counted as a failed check: the checks
    recorded with record() gate what B-RTR itself does. When one starts passing, the defect is
    fixed - turn it into a record() check and drop its TODO.md entry."""
    ok = bool(ok)
    if ok:
        print(f"[GAP CLOSED] {name} - now passes; make it a checked requirement ({cause})", flush=True)
    else:
        GAPS.append(name)
        print(f"[KNOWN GAP] {name} - {cause}", flush=True)
    return ok


def summary():
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed" + (f"; {len(GAPS)} known gap(s), see TODO.md" if GAPS else ""))
    return 0 if RESULTS and all(RESULTS) else 1


# --------------------------------------------------------------------------
# Encoding
# --------------------------------------------------------------------------

def mac(ip, port):
    """A 6-octet BACnet/IP MAC (B/IP address): 4 octets of IP, 2 of UDP port."""
    return socket.inet_aton(ip) + struct.pack(">H", port)


def mac_text(octets):
    if len(octets) == 6:
        return f"{socket.inet_ntoa(octets[:4])}:{struct.unpack('>H', octets[4:])[0]}"
    return octets.hex()


def bvlc(npdu, broadcast=False):
    function = BVLC_ORIGINAL_BROADCAST if broadcast else BVLC_ORIGINAL_UNICAST
    return struct.pack(">BBH", BVLC_TYPE, function, 4 + len(npdu)) + npdu


def npdu(payload, network_message=None, dnet=None, dadr=b"", expecting_reply=False, hop_count=255):
    """Clause 6.2 NPDU. network_message is the message type for a network-layer message."""
    control = 0
    if network_message is not None:
        control |= 0x80
    if dnet is not None:
        control |= 0x20
    if expecting_reply:
        control |= 0x04
    out = bytes([0x01, control])
    if dnet is not None:
        out += struct.pack(">HB", dnet, len(dadr)) + dadr
        out += bytes([hop_count])
    if network_message is not None:
        out += bytes([network_message])
    return out + payload


def object_id(object_type, instance):
    return struct.pack(">I", (object_type << 22) | instance)


def context_unsigned(tag, value):
    if value < 0x100:
        body = struct.pack(">B", value)
    elif value < 0x10000:
        body = struct.pack(">H", value)
    elif value < 0x1000000:
        body = struct.pack(">I", value)[1:]
    else:
        body = struct.pack(">I", value)
    return bytes([(tag << 4) | 0x08 | len(body)]) + body


def context_object_id(tag, object_type, instance):
    return bytes([(tag << 4) | 0x08 | 4]) + object_id(object_type, instance)


def opening(tag):
    return bytes([(tag << 4) | 0x0E])


def closing(tag):
    return bytes([(tag << 4) | 0x0F])


def confirmed_request(invoke_id, service, parameters):
    # 0x00 = confirmed request, unsegmented, segmented response not accepted;
    # 0x05 = max segments unspecified, max APDU 1476 octets.
    return bytes([0x00, 0x05, invoke_id, service]) + parameters


def read_property_request(invoke_id, object_type, instance, property_identifier):
    return confirmed_request(invoke_id, SERVICE_READ_PROPERTY,
                             context_object_id(0, object_type, instance) +
                             context_unsigned(1, property_identifier))


def group_member(object_type, instance, property_identifiers):
    """One BACnetReadAccessSpecification (cl. 21) - an element of List_Of_Group_Members."""
    out = context_object_id(0, object_type, instance) + opening(1)
    for property_identifier in property_identifiers:
        out += context_unsigned(0, property_identifier)
    return out + closing(1)


def list_element_request(invoke_id, service, object_type, instance, property_identifier, elements):
    """AddListElement / RemoveListElement (cl. 15.1 / 15.2)."""
    return confirmed_request(invoke_id, service,
                             context_object_id(0, object_type, instance) +
                             context_unsigned(1, property_identifier) +
                             opening(3) + b"".join(elements) + closing(3))


# --------------------------------------------------------------------------
# Decoding
# --------------------------------------------------------------------------

class Frame:
    """One received BACnet/IP datagram, decoded down to the APDU or network message."""

    def __init__(self, data, source):
        self.raw = data
        self.source = source          # (ip, udp port) the datagram came from
        self.bvlc_function = None
        self.snet = None
        self.sadr = b""
        self.dnet = None
        self.dadr = b""
        self.network_message = None
        self.payload = b""            # the APDU, or the network message's data
        self.ok = self._decode(data)

    def _decode(self, data):
        if len(data) < 6 or data[0] != BVLC_TYPE:
            return False
        self.bvlc_function = data[1]
        offset = 4
        if self.bvlc_function == BVLC_FORWARDED_NPDU:
            offset += 6
        npdu_octets = data[offset:]
        if len(npdu_octets) < 2 or npdu_octets[0] != 0x01:
            return False
        control = npdu_octets[1]
        position = 2
        if control & 0x20:
            self.dnet, length = struct.unpack(">HB", npdu_octets[position:position + 3])
            position += 3
            self.dadr = npdu_octets[position:position + length]
            position += length
        if control & 0x08:
            self.snet, length = struct.unpack(">HB", npdu_octets[position:position + 3])
            position += 3
            self.sadr = npdu_octets[position:position + length]
            position += length
        if control & 0x20:
            position += 1  # hop count
        if control & 0x80:
            self.network_message = npdu_octets[position]
            position += 1
            if self.network_message >= 0x80:
                position += 2  # vendor id
        self.payload = npdu_octets[position:]
        return True

    @property
    def pdu_type(self):
        return self.payload[0] >> 4 if self.network_message is None and self.payload else None

    @property
    def invoke_id(self):
        if self.pdu_type in (PDU_SIMPLE_ACK, PDU_COMPLEX_ACK, PDU_ERROR, PDU_REJECT, PDU_ABORT):
            return self.payload[1]
        return None

    @property
    def service(self):
        if self.pdu_type in (PDU_SIMPLE_ACK, PDU_COMPLEX_ACK, PDU_ERROR):
            return self.payload[2]
        return None

    def networks(self):
        """The network numbers an I-Am-Router-To-Network lists."""
        return [struct.unpack(">H", self.payload[i:i + 2])[0] for i in range(0, len(self.payload) - 1, 2)]

    def describe(self):
        text = f"from {self.source[0]}:{self.source[1]}"
        if self.snet is not None:
            text += f" SNET={self.snet} SADR={mac_text(self.sadr)}"
        if self.dnet is not None:
            text += f" DNET={self.dnet}"
        if self.network_message is not None:
            text += f" network-message=0x{self.network_message:02X} data={self.payload.hex()}"
        else:
            text += f" APDU={self.payload.hex()}"
        return text


def read_tag(data, position):
    """One clause 20.2.1 tag. Returns (number, is_context, kind, value_bytes, next_position);
    kind is 'open', 'close' or 'value'."""
    first = data[position]
    number = first >> 4
    is_context = bool(first & 0x08)
    length_value = first & 0x07
    position += 1
    if number == 0x0F:
        number = data[position]
        position += 1
    if is_context and length_value == 6:
        return number, True, "open", b"", position
    if is_context and length_value == 7:
        return number, True, "close", b"", position
    if length_value == 5:
        length_value = data[position]
        position += 1
        if length_value == 254:
            length_value = struct.unpack(">H", data[position:position + 2])[0]
            position += 2
        elif length_value == 255:
            length_value = struct.unpack(">I", data[position:position + 4])[0]
            position += 4
    if not is_context and number == 1:  # application BOOLEAN keeps its value in the length field
        return number, False, "value", bytes([length_value]), position
    return number, is_context, "value", data[position:position + length_value], position + length_value


def read_property_value(apdu):
    """The value octets inside a ReadProperty ComplexACK's [3] opening/closing tags."""
    position = 3
    while position < len(apdu):
        number, is_context, kind, _, position = read_tag(apdu, position)
        if is_context and number == 3 and kind == "open":
            depth = 1
            start = position
            while depth:
                tag_start = position
                number, is_context, kind, _, position = read_tag(apdu, position)
                if kind == "open":
                    depth += 1
                elif kind == "close":
                    depth -= 1
                    if depth == 0:
                        return apdu[start:tag_start]
    return None


def group_members(value):
    """Decode List_Of_Group_Members into {(object_type, instance): [property identifiers]}."""
    members = {}
    position = 0
    current = None
    while position < len(value):
        number, is_context, kind, body, position = read_tag(value, position)
        if kind == "value" and is_context and number == 0 and len(body) == 4 and current is None:
            raw = struct.unpack(">I", body)[0]
            current = (raw >> 22, raw & 0x3FFFFF)
            members[current] = []
        elif kind == "value" and is_context and number == 0 and current is not None:
            members[current].append(int.from_bytes(body, "big"))
        elif kind == "close" and number == 1:
            current = None
    return members


def character_string(value):
    number, is_context, kind, body, _ = read_tag(value, 0)
    if is_context or number != 7 or not body:
        return None
    return body[1:].decode("utf-8", errors="replace")


# --------------------------------------------------------------------------
# Sockets and processes
# --------------------------------------------------------------------------

class Endpoint:
    """A UDP socket on 127.0.0.1 that sends frames and collects the replies."""

    def __init__(self, port=0, bind_ip="127.0.0.1", reuse=False):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        if reuse:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.bind((bind_ip, port))
        self.port = self.sock.getsockname()[1]
        self.frames = []

    def send(self, frame, port, ip="127.0.0.1"):
        self.sock.sendto(frame, (ip, port))

    def collect(self, seconds):
        """Read every datagram arriving in the next `seconds`."""
        deadline = time.monotonic() + seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return self.frames
            self.sock.settimeout(remaining)
            try:
                data, source = self.sock.recvfrom(2048)
            except socket.timeout:
                return self.frames
            self.frames.append(Frame(data, source))

    def wait_for(self, predicate, seconds):
        """The first frame (already received or arriving within `seconds`) that matches."""
        deadline = time.monotonic() + seconds
        seen = 0
        while True:
            for frame in self.frames[seen:]:
                if frame.ok and predicate(frame):
                    return frame
            seen = len(self.frames)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            self.sock.settimeout(remaining)
            try:
                data, source = self.sock.recvfrom(2048)
            except socket.timeout:
                return None
            self.frames.append(Frame(data, source))

    def close(self):
        self.sock.close()


def default_exe(name):
    for candidate in (REPO / "build" / name, REPO / "build" / "Release" / f"{name}.exe", REPO / "build" / f"{name}.exe"):
        if candidate.exists():
            return candidate
    return REPO / "build" / name


class Program:
    """A running example, its console captured to a file, stopped with 'q'."""

    def __init__(self, exe, arguments, label):
        self.label = label
        self.log = tempfile.NamedTemporaryFile(prefix=f"{label}-", suffix=".log", delete=False)
        self.process = subprocess.Popen([str(exe)] + arguments, stdin=subprocess.PIPE,
                                        stdout=self.log, stderr=subprocess.STDOUT)

    def wait_ready(self, seconds=20):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                return False
            if "ready" in self.output():
                return True
            time.sleep(0.1)
        return False

    def output(self):
        with open(self.log.name, "r", errors="replace") as handle:
            return handle.read()

    def stop(self):
        if self.process.poll() is None:
            try:
                self.process.stdin.write(b"q")
                self.process.stdin.flush()
                self.process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                self.process.kill()
                self.process.wait()

    def keep_log(self):
        print(f"      ({self.label} console: {self.log.name})")


def broadcast_listener(broadcast_ip, port):
    """Receives what the router BROADCASTS on one of its ports, and nothing it is sent unicast.

    Bound to the broadcast address itself (not 0.0.0.0), so unicast datagrams for the
    router's own socket on the same port still reach the router - only datagrams addressed
    to broadcast_ip:port are delivered here too. Both sockets set SO_REUSEADDR, which is
    what lets a second socket share the port; that sharing is POSIX behaviour, so these
    broadcast checks run on Linux/macOS (Windows' SO_EXCLUSIVEADDRUSE, which common/
    sets deliberately, refuses it)."""
    return Endpoint(port, bind_ip=broadcast_ip, reuse=True)


def learn_broadcast_address(args):
    """The local broadcast address the router sends to, read from its own TX log line."""
    probe = start_router(args, "router-probe")
    try:
        found = re.search(r"TX \d+ bytes to (\d+\.\d+\.\d+\.\d+):%d \(broadcast\)" % args.port, probe.output())
    finally:
        probe.stop()
    if not found:
        sys.exit("could not find the router's broadcast address in its console")
    time.sleep(0.5)
    return found.group(1)


def add_common_arguments(parser):
    parser.add_argument("--exe", default=str(default_exe("BACnetExampleBRTR")), help="path to BACnetExampleBRTR")
    parser.add_argument("--port", type=int, default=47880,
                        help="router Network Port 1's UDP port; Network Port 2 is --port + 1 (default 47880)")


def start_router(args, label="router"):
    router = Program(args.exe, ["--port", str(args.port), "--port2", str(args.port + 1)], label)
    if not router.wait_ready():
        print(router.output())
        router.stop()
        sys.exit(f"{label} did not reach 'ready' - see the console above")
    return router
