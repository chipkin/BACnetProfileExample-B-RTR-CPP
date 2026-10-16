# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - unreleased

### Added

- **`common/` 3.4.0, `wiretest/` 0.6.0, discovery Wire Test** (2026-10-15).
  `common/` 3.4.0 (from `BACnetProfileExample-B-SS-CPP` `5d78299`, verbatim)
  sends a broadcast the stack addresses to this socket's own address to the
  subnet broadcast; no B-RTR check changed result. `wiretest/` 0.6.0 (from
  `BACnetProfileExample-B-LS-CPP`, verbatim); no test needed a change. New
  `tests/discovery_test.py`, the series' discovery Wire Test from B-SS-CPP (Who-Is
  with one visible `[RETRY]`, then every property of the router's ten objects
  reads as a value), in `run_wire_tests.py` and as a Linux step in `release.yml`.
  Wire Tests 2026-10-15, `--port 47960`: Linux (WSL2) discovery 19/19, routing
  13/13, router discovery 16/16 (2 known gaps, #3931), broadcast forwarding
  17/17, routing table 8/8, list element 10/10, 0 `[RETRY]`; Windows static
  discovery 19/19, routing table 8/8, list element 10/10, 0 `[RETRY]` (the three
  broadcast-capturing scripts stop at their bind there, as before).
- **Each Network Port's `Routing_Table`** (cl. 12.56.62) is now served, and
  right: Network Port 1 reads an empty list, Network Port 2 reads network 3
  (the demonstration route), and neither lists a directly connected network.
  The stack enables and fills it while routing is on (stack #2511), so
  `main.cpp` only drops its "intentionally not enabled" note. New
  `tests/routing_table_test.py`, which also checks that a Network-Number-Is is
  attributed to the port it arrived on (stack #3815); it runs on Windows too.
  Both checks fail against the old pin (`tests/README.md`).
- **`wiretest/` 0.5.0** (from `BACnetProfileExample-B-BBMD-CPP`, verbatim):
  `client.Client`, Annex J BVLL builders, decoding helpers and Windows
  `ConnectionResetError` fixes - additive over 0.2.0, the existing tests run
  unchanged.

- **Device discovery across the router.** `common/` 3.2.0 (synced from
  `BACnetProfileExample-B-SS-CPP`) sends a frame the stack hands it with no
  connection string to the port's local broadcast address, as the stack's
  send-callback contract requires. So the router now re-broadcasts a remote
  (DNET = 2) or global (DNET = 0xFFFF) Who-Is on network 2 and the answer
  comes back, searches with Who-Is-Router-To-Network before rejecting an
  unknown network, and its own start-up I-Am-Router-To-Network reaches the
  wire (the `Failed to send the start-up IAmRouterToNetwork` errors are gone).
  New `tests/broadcast_forwarding_test.py`; the search in
  `tests/routing_test.py` is now a counted check instead of a KNOWN GAP. Each
  new check fails with `common/` 3.0.0 (`tests/README.md`). `common/` 3.2.0
  also brings 3.1.0's `k` key (`KeyCommand::SimulatedPeerToggle`), which this
  example does not use.
- **`wiretest/` 0.2.0:** `SimulatedDevice(..., broadcast=(ip, port))` hears
  its network's broadcasts; `codec.i_am_device_instance()`.

- **The router forwards between its two networks, and Wire Tests prove it.**
  New `tests/` (run all with `tests/run_wire_tests.py`) start the router and a
  Python-simulated Peer device behind Network Port 2: a ReadProperty sent
  from network 1 with DNET = 2 reaches the device and the ComplexACK comes
  back with SNET = 2; a message for an unknown network gets
  Reject-Message-To-Network (reason 1); Who-Is-Router-To-Network is answered
  on both ports without the ingress network; the start-up
  I-Am-Router-To-Network / Network-Number-Is are right for each port; both
  ports read back their own `Network_Number`. Each check was shown to fail
  with its feature removed (`tests/README.md`).
- **`wiretest/` 0.1.0**, the series' shared Wiretest Harness (vendored like
  `common/`, own `WIRETEST_VERSION` and `wiretest/CHANGELOG.md`): BACnet/IP
  client, BVLC/NPDU/APDU codec with DNET/SNET and network layer messages,
  process control, and `SimulatedDevice`, a Python Peer.
- **DM-LM-B:** Group 1 "Olive", its `List_Of_Group_Members` held by the stack
  (`BACnetStack_AddGroupObject`, one starting member, made writable), and
  AddListElement / RemoveListElement enabled. `tests/list_element_test.py`
  adds and removes a member. Colour "Olive" claimed for the Group object type
  in the series colour table.

### Changed

- CAS BACnet Stack pinned at `6.x` @ `64b2cfac` (reports 6.0.23), which gives
  each BACnet/IP Network Port object its own datalink (stack #2037), compiles
  AddListElement / RemoveListElement into the customer build (stack #2033),
  keeps `Routing_Table` per port (#2511), attributes Network-Number-Is to its
  ingress port (#3815) and links outside a test-tool build again (#3850).
  `Protocol_Revision` is now 30, the stack default at this pin. No call site
  changed.
- **`Segmentation_Supported` is now `segmented-both`** (was `no-segmentation`):
  the stack at this pin compiles segmentation into the customer build (#2992)
  and serves `Max_Segments_Accepted` 16 and `APDU_Segment_Timeout` 5000 ms.
  `docs/PICS.md` section 5 says so.
- `common/` 3.3.0 (synced from `BACnetProfileExample-B-SS-CPP` `b640a81`):
  adds the `o` / `f` / `p` key commands for the door examples; this example
  does not use them.
- `main.cpp` no longer sends I-Am-Router-To-Network at start-up: the stack
  sends its own on the first Tick, with the same per-port lists, now that
  `common/` delivers it. The `r` key still sends one.
- The start-up / `r`-key I-Am-Router-To-Network lists, per port, the networks
  reachable through the router from that port (networks 2 and 3 on Network
  Port 1, network 1 on Network Port 2), as cl. 6.6.2 requires. It listed
  networks 1 and 2 on both ports.
- The Device `Description`, the BIBB claims (README, `docs/PICS.md`, the
  `main.cpp` header) and `docs/PICS.md` section 9 describe a router that
  forwards. DM-DDB-A is no longer claimed: the example never initiates Who-Is,
  and 135-2024 Annex L.7 requires DM-DDB-B for B-RTR. `docs/PICS.md` section 3
  records the DM-DCC-B decision against Annex L.7 / L.7.1.
- `TODO.md` lists the one gap that remains, in the stack: it answers
  Who-Is-Router-To-Network unicast (#3931).

## [1.0.2] - unreleased

### Changed

- **Device renamed from the series' colour placeholder "Rainbow" to "Chipkin
  Example B-RTR"** so devices from different examples in the series are
  distinguishable from each other on the same BACnet network - every example
  previously announced the identical Object_Name "Rainbow", which made two
  examples on one subnet indistinguishable by name. Sub-object names (Analog
  Input 1 "Bronze", etc.) are unchanged - only the Device object's name
  changed. `docs/colour-table.md` (series root) updated to match. APP_VERSION
  bumped 1.0.1 -> 1.0.2.

## [Unreleased]

### Changed — documentation restructure, single-command build

- **README.md cut down to what this example is.** It now covers only the
  B-RTR profile, the device this example creates, the BIBBs/services/objects
  it supports, how to build and run it, and how to verify it. It links to the
  releases page and to the new TUTORIAL.md/docs/PICS.md near the top. Removed:
  the "part of the series" / "you can start here" framing, the generic
  explanation of what a device profile is, the detailed F-MULTIPORT/F-ROUTER
  narrative (moved to TUTORIAL.md), the "Before you ship" table (moved into
  `main.cpp` comments), the "Get the code" and "Link mode" sections, the
  Troubleshooting table (moved to TUTORIAL.md), and the "Objects and
  properties" section (moved to `docs/PICS.md`).
- **New [TUTORIAL.md](TUTORIAL.md)** holds the long-form material the README
  used to carry: extending the example (including the silent-failure warning
  for adding a second object), the F-MULTIPORT and F-ROUTER walkthroughs
  (including the router-forwarding limitation, carried over verbatim), what
  each object type needs the application to serve, who serves what for a
  representative commandable object, how to review a change against the
  conformance statement, and troubleshooting.
- **New [docs/PICS.md](docs/PICS.md)**, a Protocol Implementation Conformance
  Statement in the ANSI/ASHRAE 135 Annex A shape (product description, profile
  claimed, BIBBs, services, segmentation, object types, data link layer,
  address binding, networking options, character sets), with the generated
  objects-and-properties tables as its penultimate section. Section 9
  (networking options) spells out precisely what router configuration does
  and does not do at this stack pin - it does not claim cross-network
  forwarding works.
- **`docs/objects.json`'s Device entry now separates `stack` from `accepted`**,
  matching the shape used across the series: device-wide facts the stack
  computes (`Object_List`, `Protocol_Version`/`Revision`,
  `Protocol_Services/Object_Types_Supported`, `Device_Address_Binding`) are
  now labelled plain `stack` in the generated PICS instead of `stack default,
  accepted`; the actual stack-configured defaults (APDU limits, segmentation,
  system status, database revision) stay under `accepted`. Regenerated with
  `tools/gen-objects-properties.py` - zero ⚠ rows.
- **Build is `cmake -B build -S .` and nothing else, on every platform.** The
  documented build no longer calls `tools/build-stack-static.sh`, which lives
  in the example-series repository and is therefore not available to a
  customer who downloads this repository on its own, and no longer links a
  prebuilt STATIC library. The example now builds in the adapter's default
  SOURCE mode: the stack's sources are compiled into the executable, so there
  is no library to build first. `CMakeLists.txt`, `AGENTS.md` and the release
  workflow were updated to match; the workflow no longer builds/caches the
  STATIC library or carries matrix `lib:` entries, configures without a
  link-mode flag, asserts `CAS_BACNET_STACK_LINK=SOURCE` (was `STATIC`), sets
  `"link_mode": "SOURCE"` in the published metrics JSON, and packages
  `TUTORIAL.md`/`docs/PICS.md` alongside the binary.
- **The "Before you ship" guidance moved into `main.cpp`**, as a comment next
  to each constant in the `CHANGE ALL OF THIS BEFORE YOU SHIP` block,
  including the warning that `DEVICE_NAME` is a compile-time constant here and
  must be made per-unit configurable (serial number, DIP switches, config
  file, or a `--deviceName` argument) in a real product, and that the two
  network numbers must be unique across the whole internetwork like the
  device instance.
- **Footprint table now documents the SOURCE-mode build.** The v1.0.0 numbers
  were measured from a STATIC-linked build; the table now notes that the next
  release refreshes them under the documented SOURCE build, matching the
  series convention.

## [1.0.1] - unreleased

### Fixed

- **`Application_Software_Version` (12) and `Firmware_Revision` (44) were
  hardcoded and never wired up**, despite a comment flagging the gap
  ("Change both to your product's REAL firmware / application software
  versions"). Fixed: `Application_Software_Version` now reads `APP_VERSION`
  directly (one source of truth, can't drift from `--version`'s own banner).
  `Firmware_Revision` is now built at runtime from the CAS BACnet Stack's own
  `BACnetStack_GetAPIMajorVersion()`/`GetAPIMinorVersion()`/
  `GetAPIPatchVersion()`/`GetAPIBuildVersion()` (the same 4 calls
  `common/CASExampleHelper.cpp`'s `PrintVersion()` already uses for the
  startup banner), populated once right after `LoadBACnetFunctions()`
  succeeds. Code-read verification: `Application_Software_Version` now
  returns `"1.0.1"`, `Firmware_Revision` now returns the pinned stack's real
  `major.minor.patch.build` (e.g. `"6.0.21.0"`) instead of the stale
  hardcoded `"1.0.0"` for both.

## [1.0.0] - unreleased

### Added

- First release: implements the **B-RTR (Router)** profile - a stand-alone
  BACnet router with two BACnet/IP Network Port objects ("Vermilion",
  "Vermilion 2") and physical inter-datalink routing between them.
- BIBBs: DS-RP-B, DS-WP-B, DM-DDB-A/B, DM-DOB-B, NM-RC-B (partial - see below).
- Objects: Device 389018 "Rainbow"; Analog/Binary/Multi-State Input 1
  ("Bronze"/"Emerald"/"Hot Pink"); commandable Analog/Binary/Multi-State
  Output 1 ("Chartreuse"/"Fuchsia"/"Indigo"); two Network Ports ("Vermilion" /
  network 1, "Vermilion 2" / network 2).
- Seeded from `BACnetProfileExample-B-ASC-CPP` minus DeviceCommunicationControl
  (DM-DCC-B), per the profile card.
- **F-MULTIPORT** (series-canonical): uses `common/` 2.3.0's multi-port
  `SetupUDP(port, networkPortInstance)` / `SendIAm(deviceInstance,
  networkPortInstance)` overloads to own two independent UDP sockets, one per
  Network Port.
- **F-ROUTER** (series-canonical): `BACnetStack_AddRouterPort`,
  `BACnetStack_AddRouterRoute` (one demonstration-only route),
  `BACnetStack_SetRouterEnabled`, `BACnetStack_SendIAmRouterToNetwork` (also
  bound to the new `r` key, `common/` 2.4.0), `BACnetStack_SendWhoIsRouterToNetwork`,
  `BACnetStack_SendNetworkNumberIs`.
- Pinned to CAS BACnet Stack `6.x` @ `abd4cee1` (reports 6.0.21), linked as a
  prebuilt STATIC library (`tools/build-stack-static.sh`).
- Vendors `common/` 2.5.0 (adds `PROPERTY_IDENTIFIER_ROUTING_TABLE` and the
  `r` key on top of 2.3.0's multi-port sockets).

### Known gaps (see `TODO.md`)

- **DM-LM-B (AddListElement/RemoveListElement, services 8/9) not implemented.**
  The customer-facing STATIC build of the pinned stack does not compile in
  `STACK_OPTION_DM_LM_LIST_MANIPULATION`. [stack issue #2033](https://github.com/chipkin/cas-bacnet-stack/issues/2033)
- **Inter-network NPDU forwarding does not work.** The pinned stack holds one
  internal datalink instance per network type; two BACnet/IP router ports
  cannot both attribute ingress traffic, so nothing is actually forwarded
  between the two networks, even though router configuration
  (`AddRouterPort`/`AddRouterRoute`/`SetRouterEnabled`) succeeds.
  [stack issue #2037](https://github.com/chipkin/cas-bacnet-stack/issues/2037)
- **`Routing_Table` cannot be read.** Enabling it and reading it aborts the
  request; the pinned stack has no `UseCallbackGetList` case for Network
  Port/Routing_Table outside a test-tool build. Not enabled in this example.
  [stack issue #2038](https://github.com/chipkin/cas-bacnet-stack/issues/2038)

### Verified

- STATIC build, zero warnings from `main.cpp`/`common/`.
- Live-client wire verification: ReadProperty of the Device and
  both Network Port objects directly on each port; Network_Number = 1/2 and
  Network_Number_Quality = configured on the respective ports; WriteProperty
  + readback on Analog Output 1; I-Am-Router-To-Network transmission on both
  ports at start-up and on the `r` key.
