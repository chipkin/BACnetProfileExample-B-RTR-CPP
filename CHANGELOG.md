# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Updated to CAS BACnet Stack 6.x `1cafa459` (6.4.0, 2026-12-25); no example code
  changed. The PICS Firmware Revision is now 6.4.0.0.
- **VeriBACnet project** refreshed on stack 6.4.0: 117 tests selected, was 108. The run on 2026-12-25 (VeriBACnet 0.22.0, unattended): 51 PASS, 66 SKIP, 0 FAIL.
  `tests/veribacnet/RESULTS.md` still describes an earlier run.

## [1.3.0] - 2026-12-09

### Added

- **DeviceCommunicationControl (DM-DCC-B), an extra B-RTR does not require.**
  New `main.cpp` section 6 checks the optional password with common/'s
  `PasswordMatches` and accepts enable and disable-initiation; `main()` is now
  section 7. The README, PICS, TUTORIAL and VeriBACnet project files mark it
  "not required by B-RTR".
- **`--dcc-password <string>`** sets that password at start-up (default empty:
  no password required). `--help` lists it.
- **`tests/dcc_test.py`**: a wrong or missing password is refused with
  `password-failure`, the deprecated `disable` with `service-request-denied`;
  disable-initiation and enable with the right password are accepted and the
  router keeps answering. Run by `run_wire_tests.py`;
  `configuration_test.py` now expects `--dcc-password` in `--help`.

### Changed

- Updated to CAS BACnet Stack 6.x `343774c8` (6.3.0, 2026-12-09). The PICS
  Firmware Revision is now 6.3.0.0, and the VeriBACnet project (device snapshot,
  EPICS and IUT description) is re-captured from the 6.3.0 build.
- `common/` updated to 3.7.0 (shared password check, `--help` hook).
- The answer to Who-Is-Router-To-Network is now checked to go out with a
  broadcast MAC address (cl. 6.4.2). It was a known gap until stack 6.1.2 fixed
  it; README, PICS, TODO and tests/README no longer list it.
- Device Description names DM-DCC-B as an extra.
- **`--help` lists `--port2` through common/'s `SetExampleOptionsHelp`**
  (`PrintExampleOptions()` in `main.cpp`), after the shared options, instead of
  `main()` printing it after the shared help.
- **`tests/discovery_test.py`** describes its three named Network Port reads
  instead of citing issue numbers, in its comments and check messages.
- **README in the series order:** a new "What is the B-RTR (Router) profile?"
  and "The scenario" (a client on network 1 reads a device on network 2), then
  what the example supports, and the rest; "Verify" is followed by a new
  "Wire Tests" section listing the seven scripts. The one known gap is
  summarised under "What this example supports" and described in `TODO.md`
  (#8). DM-LM-B is marked as beyond the B-RTR profile.
- **`main.cpp` sections 1 to 6 are named by what they do**, and the header says
  where the router is: section 2 (the two networks), section 5 (the
  announcements) and the router steps in `main()`; sections 1, 3 and 4 are the
  ordinary device. The Get-callback section explains the `errorCode` argument
  here instead of pointing to another repository's `main.cpp`. The header
  lists every command-line option, `--deviceName` and `--xml` included (#8).
- **Links to the stack documentation on bacnetstack.com:** the B-RTR profile
  page, every BIBB in the table, routing between physical ports, the routing
  API, Network Port objects, building the examples and presets (with what
  `STACK_OPTION_PROFILE_B_RTR` leaves out), troubleshooting and debug logging,
  the new-device checklist, serving property values, the property callbacks,
  DeviceCommunicationControl (PICS) and the `BACnetStack_Tick()` lifecycle. The
  README's "What is BACnet?" now points to the BACnet primer (#8).
- **The profile example table** links each profile to its bacnetstack.com page,
  and names the stack issues blocked examples wait on without linking them.
- **Plain words, no internal material:** the F-MULTIPORT / F-ROUTER tags,
  helper-version history, "Profile Function" and the pointers to
  `docs/colour-table.md` (not in this repository) are gone from the code,
  README, TUTORIAL, PICS, `docs/objects.json` and the tests' README; private
  stack issue links, pin history and test-run notes are gone from `TODO.md`.
  Where the code came from is in AGENTS.md. `docs/plan.md` (a stub) is removed
  (#8).
- `common/` 3.7.0 also keeps the device clock it hands the stack
  (`SetClockOffsetSeconds`, `GetDeviceTime`), for the examples that execute
  TimeSynchronization; this example does not, so nothing changes here.
- `wiretest/` (the series' shared test harness) updated from 0.6.0 to 0.7.0. It
  only adds helpers; the Wire Tests are unchanged.
- CI: the checkout no longer leaves the access token in `.git/config`
  (`persist-credentials: false`). CI runs every Wire Test
  (`tests/run_wire_tests.py`), not only discovery: all eight pass on Linux.
- docs/PICS.md gives Firmware Revision 6.1.2.0, the stack this example is built
  on.

### Fixed

- **The start-up Network-Number-Is and Who-Is-Router-To-Network sends are
  checked:** a failed send prints an `Error:` line naming the message and the
  port; the router still starts, as before (#8).
- **A declined `Object_Name` is described as reading "Object <type>,<instance>"**
  in TUTORIAL.md, as the stack answers at 6.x, not "undefined". The unused
  Network Port `APDU_Length` branch is removed: the stack answers it (#8).
- **A CharacterString that fills the stack's buffer is cut one octet shorter**
  (`ReturnCharacterString`): the stack holds at most `maxElementCount - 1`
  octets and refuses a string that fills the whole buffer.
- On Windows, `tests/run_wire_tests.py` reports the three broadcast-capture Wire
  Tests as SKIP (they need Linux or macOS) instead of FAILED, and still exits 0
  when every test that can run passes.
- **The VeriBACnet project matches this build again**, so its 7.1.1 and 7.1.3
  pass (they failed). The device snapshot is re-captured; the EPICS and IUT
  description give Firmware_Revision 6.1.2.0 (they had 6.0.23.0), and the EPICS
  lists the Network Port's BBMD_Accept_FD_Registrations,
  BBMD_Broadcast_Distribution_Table and BBMD_Foreign_Device_Table, which stack
  6.1.2 lists on every BACnet/IP port it can make a BBMD (Table 12-71.3,
  footnote 4).
- The Device's Description is 246 characters; it was 277, and the stack returned
  only the first 255 ("... each with its ow"). The comment above it now gives
  the limit, as in the other examples. The VeriBACnet EPICS has the new text.

## [1.2.1] - 2026-11-02

Built on CAS BACnet Stack 6.x (`1e7dffe2b`).

### Changed

- **CAS BACnet Stack moved to 6.x `1e7dffe2b`.**
- **Vendored `common/` updated to 3.6.1** (see `common/CHANGELOG.md`). At this
  stack revision the example chooses the address of a broadcast the stack sends
  without a destination address, such as the I-Am that answers a Who-Is or the
  router's own I-Am-Router-To-Network. Such a broadcast now also goes, as a
  unicast, to the last peer that sent from a UDP port other than the example's
  own, so a client on the same computer but on another port hears the answer.
  Only frames the stack addresses itself are copied (network layer messages,
  I-Am and I-Have).
- **Documentation**: README, PICS and `TODO.md` name the new stack revision;
  `TODO.md` records the broadcast fix below. The profile example table in the
  README is the same in every example (each blocked example names its open
  stack issue).

### Fixed

- **The router no longer forwards its own broadcasts again.** With both Network
  Ports on one host, each port heard the other's broadcasts and the stack
  forwarded them again, so a Who-Is or a forwarded broadcast could repeat
  thousands of times. The stack now drops a broadcast whose source is the
  receiving port's own address
  ([chipkin/cas-bacnet-stack#4604](https://github.com/chipkin/cas-bacnet-stack/issues/4604)).

## [1.2.0] - 2026-10-27

Built on CAS BACnet Stack 6.x (`69b6249f`, 6.0.23).

### Added

- **`--deviceName <text>`** sets the Device's `Object_Name` at start-up (1 to 255
  bytes, no control characters; otherwise a warning and the default is kept), as
  BACnet requires it to be configurable and unique on the internetwork. The default,
  "Chipkin Example B-RTR", is unchanged and the name cannot be written over BACnet.
- **Automated self-test** `tests/configuration_test.py` covers the new option.

### Changed

- **PICS: Database_Revision reads 10** and stays there (the stack counts the objects
  added at start-up, cl. 12.11), not the default 0 the PICS listed.

### Fixed

- **`--help` lists only the options this example reads.** It no longer offers
  `--dcc-password` (this router executes no DeviceCommunicationControl), now lists
  `--port2`, and `--xml` works: it prints each frame as XML.
- **Requests no longer go unanswered on Windows** in rare timing cases (shared
  `common/` 3.5.0).

## [1.1.0] - 2026-10-16

The router now forwards between its two networks, and the example adds list
manipulation and automated tests.

Built on CAS BACnet Stack 6.x (`64b2cfac5`, 6.0.23).

### Added

- **Forwarding between networks.** A ReadProperty sent from network 1 with DNET = 2
  reaches a device on network 2 and the answer returns with SNET = 2. A message for
  an unknown network gets Reject-Message-To-Network (reason 1).
- **Device discovery across the router.** A remote (DNET = 2) or global Who-Is is
  re-broadcast on network 2, Who-Is-Router-To-Network is searched before rejecting
  an unknown network, and the start-up I-Am-Router-To-Network reaches the wire.
- **Each Network Port serves `Routing_Table`** (cl. 12.56.62): Network Port 1 reads
  an empty list and Network Port 2 reads network 3 (the demonstration route).
- **DM-LM-B:** Group 1 "Olive" with a writable `List_Of_Group_Members`, and
  AddListElement / RemoveListElement enabled.
- **Automated self-tests** under `tests/` (routing, broadcast forwarding, routing
  table, list element, router discovery, device discovery).
- **TUTORIAL.md** (extending the example, the multi-port and router patterns,
  troubleshooting) and **docs/PICS.md** (Annex A style).

### Changed

- **Segmentation is `segmented-both`** (was `no-segmentation`), with
  Max_Segments_Accepted 16 and APDU_Segment_Timeout 5000 ms. Protocol_Revision is 30.
- **I-Am-Router-To-Network lists the right networks per port** (cl. 6.6.2): networks
  2 and 3 on Network Port 1, network 1 on Network Port 2. It listed networks 1 and 2
  on both. The stack now sends the start-up message itself; the `r` key still sends
  one.
- **BIBB claims corrected:** DM-DDB-A is no longer claimed (the router never
  initiates Who-Is; Annex L.7 requires DM-DDB-B). The Device `Description`, README
  and PICS describe a router that forwards.
- **Device renamed** from "Rainbow" to "Chipkin Example B-RTR" so examples on one
  network can be told apart.
- **Build now compiles the stack source directly into the executable**:
  `cmake -B build -S .` on every platform; the series-level static-library script is
  no longer part of the build.

### Fixed

- **Application_Software_Version and Firmware_Revision** report the real build
  version and stack version instead of a fixed "1.0.0".

### Known gaps

- The stack also answers a unicast Who-Is-Router-To-Network. See [TODO.md](TODO.md).

## [1.0.0] - 2026-09-15

### Added

- First release of the **B-RTR (Router)** profile example in C++: a stand-alone
  BACnet router with two BACnet/IP Network Port objects ("Vermilion" and "Vermilion
  2", networks 1 and 2). Built on CAS BACnet Stack 6.x (`abd4cee1`, 6.0.21).
- BIBBs: DS-RP-B, DS-WP-B, DM-DDB-A/B, DM-DOB-B and NM-RC-B (partial).
- Objects: Device 389018; Analog, Binary and Multi-State Input 1; commandable Analog,
  Binary and Multi-State Output 1; two Network Ports.
- Two independent UDP sockets, one per Network Port, and router configuration with
  one demonstration route. The `r` key sends I-Am-Router-To-Network.

### Known gaps

- Forwarding between the two networks did not work in this release, although router
  configuration succeeded.
- AddListElement / RemoveListElement (DM-LM-B) and reading `Routing_Table` were not
  available.
