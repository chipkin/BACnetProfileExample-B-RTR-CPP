#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../../LICENSE.
"""DM-LM-B: AddListElement / RemoveListElement on Group 1 "Olive".

Starts the router and, from a client on network 1, against its Group 1
List_Of_Group_Members (cl. 12.14.5; one element = a ReadAccessSpecification):

  1. Group 1 exists: Object_Name is "Olive", and List_Of_Group_Members starts
     with exactly one member, Analog Input 1 (Present_Value).
  2. AddListElement (cl. 15.1) of Multi-State Input 1 (Present_Value) gets a
     SimpleACK, and a re-read shows both members, the added one with its
     property reference.
  3. RemoveListElement (cl. 15.2) of that same element gets a SimpleACK, and a
     re-read shows only Analog Input 1 again.
  4. RemoveListElement of an element that is not in the list is refused with an
     Error PDU (cl. 15.2.1.3.1: SERVICES / LIST_ELEMENT_NOT_FOUND), and the list is unchanged.

    python tests/rtr/list_element_test.py --exe build/BACnetExampleBRTR

Exit code 0 = every check passed.
"""
import argparse
import sys

import rtr_wire as wire

ERROR_CLASS_SERVICES = 5
ERROR_CODE_LIST_ELEMENT_NOT_FOUND = 81


class Client:
    def __init__(self, router_port):
        self.endpoint = wire.Endpoint()
        self.router_port = router_port
        self.invoke_id = 0

    def request(self, build):
        self.invoke_id = (self.invoke_id + 1) % 256
        invoke_id = self.invoke_id
        self.endpoint.send(wire.bvlc(wire.npdu(build(invoke_id), expecting_reply=True)), self.router_port)
        return self.endpoint.wait_for(lambda frame: frame.invoke_id == invoke_id, 3)

    def read(self, object_type, instance, property_identifier):
        answer = self.request(lambda invoke_id: wire.read_property_request(invoke_id, object_type, instance, property_identifier))
        if answer is None or answer.pdu_type != wire.PDU_COMPLEX_ACK:
            return None, answer
        return wire.read_property_value(answer.payload), answer

    def members(self):
        value, answer = self.read(wire.OBJECT_TYPE_GROUP, wire.GROUP_INSTANCE, wire.PROPERTY_LIST_OF_GROUP_MEMBERS)
        return (wire.group_members(value) if value is not None else None), answer

    def list_element(self, service, element):
        return self.request(lambda invoke_id: wire.list_element_request(
            invoke_id, service, wire.OBJECT_TYPE_GROUP, wire.GROUP_INSTANCE, wire.PROPERTY_LIST_OF_GROUP_MEMBERS, [element]))


def describe(answer):
    return answer.describe() if answer else "no answer"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    wire.add_common_arguments(parser)
    args = parser.parse_args()

    analog_input = (wire.OBJECT_TYPE_ANALOG_INPUT, 1)
    multi_state_input = (wire.OBJECT_TYPE_MULTI_STATE_INPUT, 1)
    binary_input = (wire.OBJECT_TYPE_BINARY_INPUT, 1)
    added = wire.group_member(*multi_state_input, [wire.PROPERTY_PRESENT_VALUE])
    absent = wire.group_member(*binary_input, [wire.PROPERTY_PRESENT_VALUE])

    router = wire.start_router(args)
    client = Client(args.port)
    try:
        # 1. The Group object and its starting list.
        value, answer = client.read(wire.OBJECT_TYPE_GROUP, wire.GROUP_INSTANCE, wire.PROPERTY_OBJECT_NAME)
        name = wire.character_string(value) if value is not None else None
        wire.record("Group 1 exists and is named \"Olive\"", name == "Olive", repr(name) if name else describe(answer))
        members, answer = client.members()
        wire.record("List_Of_Group_Members starts as [Analog Input 1: Present_Value]",
                    members == {analog_input: [wire.PROPERTY_PRESENT_VALUE]}, str(members) if members is not None else describe(answer))
        # Present_Value (cl. 12.14.6) is a BACnetLIST of ReadAccessResult the stack builds from the
        # members: Analog Input 1's identifier, then its Present_Value, 21.5 (REAL 0x41AC0000).
        value, answer = client.read(wire.OBJECT_TYPE_GROUP, wire.GROUP_INSTANCE, wire.PROPERTY_PRESENT_VALUE)
        expected = wire.context_object_id(0, *analog_input) + bytes.fromhex("1e2955") + bytes.fromhex("4e4441ac00004f") + bytes.fromhex("1f")
        wire.record("Present_Value reads Analog Input 1's Present_Value (21.5) through the Group",
                    value == expected, value.hex() if value is not None else describe(answer))

        # 2. AddListElement.
        answer = client.list_element(wire.SERVICE_ADD_LIST_ELEMENT, added)
        wire.record("AddListElement(Multi-State Input 1: Present_Value) gets a SimpleACK",
                    answer is not None and answer.pdu_type == wire.PDU_SIMPLE_ACK and answer.service == wire.SERVICE_ADD_LIST_ELEMENT,
                    describe(answer))
        members, answer = client.members()
        wire.record("... and the list now holds both members",
                    members == {analog_input: [wire.PROPERTY_PRESENT_VALUE], multi_state_input: [wire.PROPERTY_PRESENT_VALUE]},
                    str(members) if members is not None else describe(answer))

        # 3. RemoveListElement of the element just added.
        answer = client.list_element(wire.SERVICE_REMOVE_LIST_ELEMENT, added)
        wire.record("RemoveListElement(Multi-State Input 1: Present_Value) gets a SimpleACK",
                    answer is not None and answer.pdu_type == wire.PDU_SIMPLE_ACK and answer.service == wire.SERVICE_REMOVE_LIST_ELEMENT,
                    describe(answer))
        members, answer = client.members()
        wire.record("... and the list is back to [Analog Input 1: Present_Value]",
                    members == {analog_input: [wire.PROPERTY_PRESENT_VALUE]}, str(members) if members is not None else describe(answer))

        # 4. RemoveListElement of an element that is not there.
        answer = client.list_element(wire.SERVICE_REMOVE_LIST_ELEMENT, absent)
        is_error = answer is not None and answer.pdu_type == wire.PDU_ERROR and answer.service == wire.SERVICE_REMOVE_LIST_ELEMENT
        wire.record("RemoveListElement of an element not in the list is refused with an Error", is_error, describe(answer))
        if is_error:
            # Error PDU: 0x50, invoke ID, service, then [0] { error class, error code } for RemoveListElement
            # (cl. 21: Change-List-Error) - the two ENUMERATED values are the last two tagged items.
            tail = answer.payload[3:]
            enumerations = []
            position = 0
            while position < len(tail):
                number, is_context, kind, body, position = wire.read_tag(tail, position)
                if kind == "value" and not is_context and number == 9:
                    enumerations.append(int.from_bytes(body, "big"))
            wire.record("... error class SERVICES, code LIST_ELEMENT_NOT_FOUND",
                        enumerations[:2] == [ERROR_CLASS_SERVICES, ERROR_CODE_LIST_ELEMENT_NOT_FOUND], f"{enumerations}")
        members, answer = client.members()
        wire.record("... and the list is unchanged",
                    members == {analog_input: [wire.PROPERTY_PRESENT_VALUE]}, str(members) if members is not None else describe(answer))
    finally:
        client.endpoint.close()
        router.stop()
    if not all(wire.RESULTS):
        router.keep_log()
    return wire.summary()


if __name__ == "__main__":
    sys.exit(main())
