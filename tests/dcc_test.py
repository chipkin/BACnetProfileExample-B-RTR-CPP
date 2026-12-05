#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
# Public-domain example code (CC0) - see ../LICENSE.
"""B-RTR Wire Test: DeviceCommunicationControl, with a password (DM-DCC-B - an extra).

    python3 tests/dcc_test.py [--exe build/BACnetExampleBRTR] [--port 47880]

B-RTR does not require DM-DCC-B; this example carries it as an extra (main.cpp
section 6). Cl. 16.1.1.3.1: "If the 'Password' parameter is invalid or absent when a
password is required ... an Error-PDU with 'Error Class' = SECURITY and 'Error Code' =
PASSWORD_FAILURE shall be issued." Cl. 16.1.2: with DISABLE_INITIATION "the responding
BACnet-user shall discontinue the initiation of messages except for I-Am requests
issued in accordance with the Who-Is service procedure" - it stops initiating, and
keeps answering. The plain DISABLE (stop answering too) is deprecated, and a device at
Protocol_Revision 30 refuses it.

The router's own Device is asked on Network Port 1. What the test checks is what a
management station sees:

    1. When it fails: DISABLE_INITIATION with a wrong password, and with none ->
       SECURITY / PASSWORD_FAILURE each time; the deprecated DISABLE with the right
       password -> SERVICES / SERVICE_REQUEST_DENIED. The router still answers.
    2. DISABLE_INITIATION with the right password -> SimpleACK, and the console says
       so; a ReadProperty and a Who-Is are still answered ("disable initiation", not
       "disable").
    3. ENABLE with the right password -> SimpleACK; the router answers as before.
    4. Started without --dcc-password, the router requires none: a request with no
       password is accepted.

Exit code 0 = every check passed.
"""
import sys

import rtr_setup as setup
from rtr_setup import wiretest
from wiretest import alarm, record

PASSWORD = "olive"   # started with --dcc-password olive
DCC_DISABLE = 1      # deprecated (cl. 16.1.1.1.2); the router refuses it
ERROR_CODE_SERVICE_REQUEST_DENIED = 29
SECURITY_PASSWORD_FAILURE = (alarm.ERROR_CLASS_SECURITY, alarm.ERROR_CODE_PASSWORD_FAILURE)
SERVICES_SERVICE_REQUEST_DENIED = (alarm.ERROR_CLASS_SERVICES, ERROR_CODE_SERVICE_REQUEST_DENIED)


def dcc(client, args, enable_disable, password=None):
    return client.request(lambda invoke_id: alarm.device_communication_control_request(
        invoke_id, enable_disable, password), args.port)


def acked(answer):
    return answer.answered and answer.frame.pdu_type == wiretest.PDU_SIMPLE_ACK


def answers(client, args):
    """True if the router still answers a ReadProperty (its Device's Object_Name)."""
    answer = client.read_property(args.port, wiretest.OBJECT_TYPE_DEVICE, setup.ROUTER_DEVICE_INSTANCE,
                                  wiretest.PROPERTY_OBJECT_NAME)
    return answer.answered and answer.frame.pdu_type == wiretest.PDU_COMPLEX_ACK


def answers_who_is(client, args, attempts=3):
    """True if a Who-Is for the router, unicast to Network Port 1, gets its I-Am."""
    instance = setup.ROUTER_DEVICE_INSTANCE
    for _ in range(attempts):
        client.frames.clear()
        client.send(wiretest.bvlc(wiretest.npdu(wiretest.who_is(instance, instance))), args.port)
        if client.wait_for(lambda frame: wiretest.i_am_device_instance(frame.payload) == instance, 1.0):
            return True
    return False


def with_password(args, client):
    router = setup.start_router(args, options=["--dcc-password", PASSWORD])
    try:
        record("Started with --dcc-password: the console says a password is required (and not what it is)",
               "requires a password (--dcc-password)" in router.output() and PASSWORD not in router.output())

        # 1. When it fails.
        answer = dcc(client, args, alarm.DCC_DISABLE_INITIATION, "wrong")
        record("When it fails: DISABLE_INITIATION, wrong password -> SECURITY / PASSWORD_FAILURE",
               answer.error == SECURITY_PASSWORD_FAILURE, answer.describe())
        answer = dcc(client, args, alarm.DCC_DISABLE_INITIATION)
        record("When it fails: DISABLE_INITIATION, no password -> SECURITY / PASSWORD_FAILURE",
               answer.error == SECURITY_PASSWORD_FAILURE, answer.describe())
        answer = dcc(client, args, DCC_DISABLE, PASSWORD)
        record("When it fails: DISABLE (deprecated), right password -> SERVICES / SERVICE_REQUEST_DENIED",
               answer.error == SERVICES_SERVICE_REQUEST_DENIED, answer.describe())
        record("... and after the refusals the router still answers a ReadProperty", answers(client, args))

        # 2. Disable initiation: still answering.
        answer = dcc(client, args, alarm.DCC_DISABLE_INITIATION, PASSWORD)
        record("DISABLE_INITIATION with the right password -> SimpleACK", acked(answer), answer.describe())
        record("... the console shows the request", "DeviceCommunicationControl: disable-initiation" in router.output())
        record("... a ReadProperty is still answered", answers(client, args))
        record("... a Who-Is is still answered with an I-Am (cl. 16.1.2 exempts it)", answers_who_is(client, args))

        # 3. Enable.
        answer = dcc(client, args, alarm.DCC_ENABLE, PASSWORD)
        record("ENABLE with the right password -> SimpleACK", acked(answer), answer.describe())
        record("... the console shows the request", "DeviceCommunicationControl: enable" in router.output())
        record("... and the router answers a ReadProperty", answers(client, args))
    finally:
        router.stop()
        if not all(wiretest.results.RESULTS):
            router.keep_log()


def without_password(args, client):
    router = setup.start_router(args)
    try:
        answer = dcc(client, args, alarm.DCC_ENABLE)
        record("Started without --dcc-password: ENABLE with no password -> SimpleACK (none required)",
               acked(answer), answer.describe())
    finally:
        router.stop()
        if not all(wiretest.results.RESULTS):
            router.keep_log()


def main():
    args = setup.parser(__doc__).parse_args()
    client = wiretest.Client(retries=1)
    try:
        with_password(args, client)
        without_password(args, client)
    finally:
        client.close()
    return wiretest.summary()


if __name__ == "__main__":
    sys.exit(main())
