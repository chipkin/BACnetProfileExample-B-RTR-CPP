# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""BACnet/IP frames by hand: BVLC (Annex J), NPDU (clause 6), APDU (clause 20).

Building the octets here, rather than in a BACnet library, is the point: a wire
test says exactly what it put on the wire and checks exactly what came back.
"""
import socket
import struct

# ---------------------------------------------------------------------------
# Numbers (ANSI/ASHRAE 135-2024)
# ---------------------------------------------------------------------------

BVLC_TYPE = 0x81                       # Annex J.2
BVLC_FORWARDED_NPDU = 0x04
BVLC_ORIGINAL_UNICAST = 0x0A
BVLC_ORIGINAL_BROADCAST = 0x0B

GLOBAL_BROADCAST_NETWORK = 0xFFFF      # cl. 6.2.2

# Network layer message types (cl. 6.2.4).
NL_WHO_IS_ROUTER_TO_NETWORK = 0x00
NL_I_AM_ROUTER_TO_NETWORK = 0x01
NL_REJECT_MESSAGE_TO_NETWORK = 0x03
NL_WHAT_IS_NETWORK_NUMBER = 0x12
NL_NETWORK_NUMBER_IS = 0x13

# PDU types (cl. 20.1.1).
PDU_CONFIRMED_REQUEST = 0x0
PDU_UNCONFIRMED_REQUEST = 0x1
PDU_SIMPLE_ACK = 0x2
PDU_COMPLEX_ACK = 0x3
PDU_ERROR = 0x5
PDU_REJECT = 0x6
PDU_ABORT = 0x7

# Confirmed service choices (cl. 21).
SERVICE_ADD_LIST_ELEMENT = 8
SERVICE_REMOVE_LIST_ELEMENT = 9
SERVICE_READ_PROPERTY = 12
SERVICE_WRITE_PROPERTY = 15

# Unconfirmed service choices (cl. 21).
SERVICE_I_AM = 0
SERVICE_WHO_IS = 8

OBJECT_TYPE_ANALOG_INPUT = 0
OBJECT_TYPE_BINARY_INPUT = 3
OBJECT_TYPE_DEVICE = 8
OBJECT_TYPE_GROUP = 11
OBJECT_TYPE_MULTI_STATE_INPUT = 13
OBJECT_TYPE_NETWORK_PORT = 56

PROPERTY_LIST_OF_GROUP_MEMBERS = 53
PROPERTY_OBJECT_IDENTIFIER = 75
PROPERTY_OBJECT_NAME = 77
PROPERTY_PRESENT_VALUE = 85
PROPERTY_NETWORK_NUMBER = 425
PROPERTY_NETWORK_NUMBER_QUALITY = 426

ERROR_CLASS_OBJECT = 1
ERROR_CLASS_PROPERTY = 2
ERROR_CLASS_SERVICES = 5
ERROR_CODE_UNKNOWN_OBJECT = 31
ERROR_CODE_UNKNOWN_PROPERTY = 32
ERROR_CODE_WRITE_ACCESS_DENIED = 40
ERROR_CODE_LIST_ELEMENT_NOT_FOUND = 81

MAX_INSTANCE = 0x3FFFFF


# ---------------------------------------------------------------------------
# Addresses
# ---------------------------------------------------------------------------

def mac(ip, port):
    """A 6-octet BACnet/IP address (B/IP MAC): 4 octets of IPv4, 2 of UDP port (Annex J.1.2)."""
    return socket.inet_aton(ip) + struct.pack(">H", port)


def mac_text(octets):
    if len(octets) == 6:
        return f"{socket.inet_ntoa(octets[:4])}:{struct.unpack('>H', octets[4:])[0]}"
    return octets.hex()


# ---------------------------------------------------------------------------
# Encoding
# ---------------------------------------------------------------------------

def bvlc(npdu_octets, broadcast=False):
    function = BVLC_ORIGINAL_BROADCAST if broadcast else BVLC_ORIGINAL_UNICAST
    return struct.pack(">BBH", BVLC_TYPE, function, 4 + len(npdu_octets)) + npdu_octets


def npdu(payload, network_message=None, dnet=None, dadr=b"", snet=None, sadr=b"",
         expecting_reply=False, hop_count=255):
    """A clause 6.2 NPDU. `network_message` is the message type of a network layer message;
    otherwise `payload` is an APDU. DLEN = 0 (dadr=b"") with a DNET is a broadcast on DNET."""
    control = 0
    if network_message is not None:
        control |= 0x80
    if dnet is not None:
        control |= 0x20
    if snet is not None:
        control |= 0x08
    if expecting_reply:
        control |= 0x04
    out = bytes([0x01, control])
    if dnet is not None:
        out += struct.pack(">HB", dnet, len(dadr)) + dadr
    if snet is not None:
        out += struct.pack(">HB", snet, len(sadr)) + sadr
    if dnet is not None:
        out += bytes([hop_count])
    if network_message is not None:
        out += bytes([network_message])
    return out + payload


def object_id(object_type, instance):
    return struct.pack(">I", (object_type << 22) | instance)


def _unsigned_octets(value):
    for length in (1, 2, 3, 4):
        if value < (1 << (8 * length)):
            return value.to_bytes(length, "big")
    raise ValueError(value)


def context_unsigned(tag, value):
    body = _unsigned_octets(value)
    return bytes([(tag << 4) | 0x08 | len(body)]) + body


def context_object_id(tag, object_type, instance):
    return bytes([(tag << 4) | 0x08 | 4]) + object_id(object_type, instance)


def opening(tag):
    return bytes([(tag << 4) | 0x0E])


def closing(tag):
    return bytes([(tag << 4) | 0x0F])


def application_unsigned(value):
    body = _unsigned_octets(value)
    return bytes([0x20 | len(body)]) + body


def application_enumerated(value):
    body = _unsigned_octets(value)
    return bytes([0x90 | len(body)]) + body


def application_object_id(object_type, instance):
    return bytes([0xC4]) + object_id(object_type, instance)


def application_character_string(text):
    body = b"\x00" + text.encode("utf-8")   # character set 0 = UTF-8 (cl. 20.2.9)
    if len(body) < 5:
        return bytes([0x70 | len(body)]) + body
    return bytes([0x75, len(body)]) + body


def confirmed_request(invoke_id, service, parameters):
    # 0x00 = unsegmented, segmented response not accepted; 0x05 = max APDU 1476 octets.
    return bytes([0x00, 0x05, invoke_id, service]) + parameters


def read_property_request(invoke_id, object_type, instance, property_identifier):
    return confirmed_request(invoke_id, SERVICE_READ_PROPERTY,
                             context_object_id(0, object_type, instance) +
                             context_unsigned(1, property_identifier))


def read_property_ack(invoke_id, object_type, instance, property_identifier, value_octets):
    return (bytes([0x30, invoke_id, SERVICE_READ_PROPERTY]) +
            context_object_id(0, object_type, instance) + context_unsigned(1, property_identifier) +
            opening(3) + value_octets + closing(3))


def error_pdu(invoke_id, service, error_class, error_code):
    return bytes([0x50, invoke_id, service]) + application_enumerated(error_class) + application_enumerated(error_code)


def who_is(low=None, high=None):
    out = bytes([0x10, SERVICE_WHO_IS])
    if low is not None:
        out += context_unsigned(0, low) + context_unsigned(1, high)
    return out


def i_am(device_instance, vendor_identifier, max_apdu=1476, segmentation=3):
    return (bytes([0x10, SERVICE_I_AM]) + application_object_id(OBJECT_TYPE_DEVICE, device_instance) +
            application_unsigned(max_apdu) + application_enumerated(segmentation) +
            application_unsigned(vendor_identifier))


def read_access_specification(object_type, instance, property_identifiers):
    """One BACnetReadAccessSpecification (cl. 21) - e.g. an element of List_Of_Group_Members."""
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


# ---------------------------------------------------------------------------
# Decoding
# ---------------------------------------------------------------------------

class Frame:
    """One received BACnet/IP datagram, decoded down to the APDU or network layer message."""

    def __init__(self, data, source):
        self.raw = data
        self.source = source           # (ip, udp port) the datagram came from
        self.bvlc_function = None
        self.snet = None
        self.sadr = b""
        self.dnet = None
        self.dadr = b""
        self.expecting_reply = False
        self.network_message = None
        self.payload = b""             # the APDU, or the network layer message's data
        self.ok = self._decode(data)

    def _decode(self, data):
        if len(data) < 6 or data[0] != BVLC_TYPE:
            return False
        self.bvlc_function = data[1]
        offset = 4
        if self.bvlc_function == BVLC_FORWARDED_NPDU:
            offset += 6
        octets = data[offset:]
        if len(octets) < 2 or octets[0] != 0x01:
            return False
        control = octets[1]
        self.expecting_reply = bool(control & 0x04)
        position = 2
        if control & 0x20:
            self.dnet, length = struct.unpack(">HB", octets[position:position + 3])
            position += 3
            self.dadr = octets[position:position + length]
            position += length
        if control & 0x08:
            self.snet, length = struct.unpack(">HB", octets[position:position + 3])
            position += 3
            self.sadr = octets[position:position + length]
            position += length
        if control & 0x20:
            position += 1  # hop count
        if control & 0x80:
            self.network_message = octets[position]
            position += 1
            if self.network_message >= 0x80:
                position += 2  # vendor id
        self.payload = octets[position:]
        return True

    @property
    def pdu_type(self):
        return self.payload[0] >> 4 if self.network_message is None and self.payload else None

    @property
    def invoke_id(self):
        if self.pdu_type in (PDU_SIMPLE_ACK, PDU_COMPLEX_ACK, PDU_ERROR, PDU_REJECT, PDU_ABORT):
            return self.payload[1]
        if self.pdu_type == PDU_CONFIRMED_REQUEST and len(self.payload) > 2:
            return self.payload[2]
        return None

    @property
    def service(self):
        if self.pdu_type in (PDU_SIMPLE_ACK, PDU_COMPLEX_ACK, PDU_ERROR):
            return self.payload[2]
        if self.pdu_type == PDU_CONFIRMED_REQUEST and len(self.payload) > 3:
            return self.payload[3]
        if self.pdu_type == PDU_UNCONFIRMED_REQUEST and len(self.payload) > 1:
            return self.payload[1]
        return None

    def networks(self):
        """The network numbers an I-Am-Router-To-Network lists (cl. 6.4.2)."""
        return [struct.unpack(">H", self.payload[offset:offset + 2])[0] for offset in range(0, len(self.payload) - 1, 2)]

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


def i_am_device_instance(apdu):
    """The Device instance an I-Am APDU (cl. 16.10.2) announces, or None if `apdu` is not an I-Am."""
    if len(apdu) < 7 or apdu[0] >> 4 != PDU_UNCONFIRMED_REQUEST or apdu[1] != SERVICE_I_AM:
        return None
    number, is_context, kind, body, _ = read_tag(apdu, 2)
    if is_context or number != 12 or len(body) != 4:   # application tag 12 = BACnetObjectIdentifier
        return None
    identifier = struct.unpack(">I", body)[0]
    return identifier & MAX_INSTANCE if identifier >> 22 == OBJECT_TYPE_DEVICE else None


def read_property_value(apdu):
    """The value octets inside a ReadProperty ComplexACK's [3] opening/closing tags, or None."""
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


def parse_read_property_request(apdu):
    """(object_type, instance, property_identifier) from a ReadProperty request APDU, or None."""
    try:
        position = 4
        _, _, _, body, position = read_tag(apdu, position)
        raw = struct.unpack(">I", body)[0]
        _, _, _, property_octets, position = read_tag(apdu, position)
        return raw >> 22, raw & MAX_INSTANCE, int.from_bytes(property_octets, "big")
    except (IndexError, struct.error):
        return None


def application_values(octets):
    """Every application-tagged primitive in `octets` as (tag number, value bytes)."""
    values = []
    position = 0
    while position < len(octets):
        number, is_context, kind, body, position = read_tag(octets, position)
        if kind == "value" and not is_context:
            values.append((number, body))
    return values


def character_string(value):
    """The text of an application-tagged CharacterString, or None."""
    if not value:
        return None
    number, is_context, kind, body, _ = read_tag(value, 0)
    if is_context or number != 7 or not body:
        return None
    return body[1:].decode("utf-8", errors="replace")


def read_access_specifications(value):
    """A BACnetLIST of ReadAccessSpecification as {(object_type, instance): [property identifiers]}."""
    members = {}
    position = 0
    current = None
    while position < len(value):
        number, is_context, kind, body, position = read_tag(value, position)
        if kind == "value" and is_context and number == 0 and len(body) == 4 and current is None:
            raw = struct.unpack(">I", body)[0]
            current = (raw >> 22, raw & MAX_INSTANCE)
            members[current] = []
        elif kind == "value" and is_context and number == 0 and current is not None:
            members[current].append(int.from_bytes(body, "big"))
        elif kind == "close" and number == 1:
            current = None
    return members
