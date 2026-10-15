#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""DM-LM-B: AddListElement / RemoveListElement on Group 1 "Olive".

Starts the router and, from a client on network 1, against its Group 1
List_Of_Group_Members (cl. 12.14.5; one element = a ReadAccessSpecification):

  1. Group 1 exists: Object_Name is "Olive", and List_Of_Group_Members starts
     with exactly one member, Analog Input 1 (Present_Value); the Group's
     Present_Value (cl. 12.14.6), built by the stack, reads that member's 21.5.
  2. AddListElement (cl. 15.1) of Multi-State Input 1 (Present_Value) gets a
     SimpleACK, and a re-read shows both members, the added one with its
     property reference.
  3. RemoveListElement (cl. 15.2) of that same element gets a SimpleACK, and a
     re-read shows only Analog Input 1 again.
  4. RemoveListElement of an element that is not in the list is refused with an
     Error PDU (cl. 15.2.1.3.1: SERVICES / LIST_ELEMENT_NOT_FOUND), and the list is unchanged.

    python3 tests/list_element_test.py [--exe build/BACnetExampleBRTR] [--port 47880]

Exit code 0 = every check passed.
"""
import sys

import rtr_setup as setup
from rtr_setup import wiretest

ERROR_CLASS_SERVICES = wiretest.ERROR_CLASS_SERVICES
ERROR_CODE_LIST_ELEMENT_NOT_FOUND = wiretest.ERROR_CODE_LIST_ELEMENT_NOT_FOUND


class Client:
    def __init__(self, router_port):
        self.endpoint = wiretest.Endpoint()
        self.router_port = router_port
        self.invoke_id = 0

    def request(self, build):
        self.invoke_id = (self.invoke_id + 1) % 256
        invoke_id = self.invoke_id
        self.endpoint.send(wiretest.bvlc(wiretest.npdu(build(invoke_id), expecting_reply=True)), self.router_port)
        return self.endpoint.wait_for(lambda frame: frame.invoke_id == invoke_id, 3)

    def read(self, object_type, instance, property_identifier):
        answer = self.request(lambda invoke_id: wiretest.read_property_request(invoke_id, object_type, instance, property_identifier))
        if answer is None or answer.pdu_type != wiretest.PDU_COMPLEX_ACK:
            return None, answer
        return wiretest.read_property_value(answer.payload), answer

    def members(self):
        value, answer = self.read(wiretest.OBJECT_TYPE_GROUP, setup.GROUP_INSTANCE, wiretest.PROPERTY_LIST_OF_GROUP_MEMBERS)
        return (wiretest.read_access_specifications(value) if value is not None else None), answer

    def list_element(self, service, element):
        return self.request(lambda invoke_id: wiretest.list_element_request(
            invoke_id, service, wiretest.OBJECT_TYPE_GROUP, setup.GROUP_INSTANCE, wiretest.PROPERTY_LIST_OF_GROUP_MEMBERS, [element]))


def describe(answer):
    return answer.describe() if answer else "no answer"


def main():
    args = setup.parser(__doc__).parse_args()

    analog_input = (wiretest.OBJECT_TYPE_ANALOG_INPUT, 1)
    multi_state_input = (wiretest.OBJECT_TYPE_MULTI_STATE_INPUT, 1)
    binary_input = (wiretest.OBJECT_TYPE_BINARY_INPUT, 1)
    added = wiretest.read_access_specification(*multi_state_input, [wiretest.PROPERTY_PRESENT_VALUE])
    absent = wiretest.read_access_specification(*binary_input, [wiretest.PROPERTY_PRESENT_VALUE])

    router = setup.start_router(args)
    client = Client(args.port)
    try:
        # 1. The Group object and its starting list.
        value, answer = client.read(wiretest.OBJECT_TYPE_GROUP, setup.GROUP_INSTANCE, wiretest.PROPERTY_OBJECT_NAME)
        name = wiretest.character_string(value) if value is not None else None
        wiretest.record("Group 1 exists and is named \"Olive\"", name == "Olive", repr(name) if name else describe(answer))
        members, answer = client.members()
        wiretest.record("List_Of_Group_Members starts as [Analog Input 1: Present_Value]",
                    members == {analog_input: [wiretest.PROPERTY_PRESENT_VALUE]}, str(members) if members is not None else describe(answer))
        # Present_Value (cl. 12.14.6) is a BACnetLIST of ReadAccessResult the stack builds from the
        # members: Analog Input 1's identifier, then its Present_Value, 21.5 (REAL 0x41AC0000).
        value, answer = client.read(wiretest.OBJECT_TYPE_GROUP, setup.GROUP_INSTANCE, wiretest.PROPERTY_PRESENT_VALUE)
        expected = wiretest.context_object_id(0, *analog_input) + bytes.fromhex("1e2955") + bytes.fromhex("4e4441ac00004f") + bytes.fromhex("1f")
        wiretest.record("Present_Value reads Analog Input 1's Present_Value (21.5) through the Group",
                    value == expected, value.hex() if value is not None else describe(answer))

        # 2. AddListElement.
        answer = client.list_element(wiretest.SERVICE_ADD_LIST_ELEMENT, added)
        wiretest.record("AddListElement(Multi-State Input 1: Present_Value) gets a SimpleACK",
                    answer is not None and answer.pdu_type == wiretest.PDU_SIMPLE_ACK and answer.service == wiretest.SERVICE_ADD_LIST_ELEMENT,
                    describe(answer))
        members, answer = client.members()
        wiretest.record("... and the list now holds both members",
                    members == {analog_input: [wiretest.PROPERTY_PRESENT_VALUE], multi_state_input: [wiretest.PROPERTY_PRESENT_VALUE]},
                    str(members) if members is not None else describe(answer))

        # 3. RemoveListElement of the element just added.
        answer = client.list_element(wiretest.SERVICE_REMOVE_LIST_ELEMENT, added)
        wiretest.record("RemoveListElement(Multi-State Input 1: Present_Value) gets a SimpleACK",
                    answer is not None and answer.pdu_type == wiretest.PDU_SIMPLE_ACK and answer.service == wiretest.SERVICE_REMOVE_LIST_ELEMENT,
                    describe(answer))
        members, answer = client.members()
        wiretest.record("... and the list is back to [Analog Input 1: Present_Value]",
                    members == {analog_input: [wiretest.PROPERTY_PRESENT_VALUE]}, str(members) if members is not None else describe(answer))

        # 4. RemoveListElement of an element that is not there.
        answer = client.list_element(wiretest.SERVICE_REMOVE_LIST_ELEMENT, absent)
        is_error = answer is not None and answer.pdu_type == wiretest.PDU_ERROR and answer.service == wiretest.SERVICE_REMOVE_LIST_ELEMENT
        wiretest.record("RemoveListElement of an element not in the list is refused with an Error", is_error, describe(answer))
        if is_error:
            # Error PDU: 0x50, invoke ID, service, then [0] { error class, error code } for RemoveListElement
            # (cl. 21: Change-List-Error) - the two ENUMERATED values are the last two tagged items.
            tail = answer.payload[3:]
            enumerations = []
            position = 0
            while position < len(tail):
                number, is_context, kind, body, position = wiretest.read_tag(tail, position)
                if kind == "value" and not is_context and number == 9:
                    enumerations.append(int.from_bytes(body, "big"))
            wiretest.record("... error class SERVICES, code LIST_ELEMENT_NOT_FOUND",
                        enumerations[:2] == [ERROR_CLASS_SERVICES, ERROR_CODE_LIST_ELEMENT_NOT_FOUND], f"{enumerations}")
        members, answer = client.members()
        wiretest.record("... and the list is unchanged",
                    members == {analog_input: [wiretest.PROPERTY_PRESENT_VALUE]}, str(members) if members is not None else describe(answer))
    finally:
        client.endpoint.close()
        router.stop()
    if not all(wiretest.results.RESULTS):
        router.keep_log()
    return wiretest.summary()


if __name__ == "__main__":
    sys.exit(main())
