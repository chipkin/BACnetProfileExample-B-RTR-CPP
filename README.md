# BACnet B-RTR (Router) - C++ example

A minimal, copy-paste-friendly example showing how to implement the BACnet
**B-RTR (Router)** device profile in C++ using the
[CAS BACnet Stack](https://store.chipkin.com/services/stacks/bacnet-stack).
It is a stand-alone BACnet router: it owns **two BACnet/IP Network Port
objects**, one per network it joins, and **forwards** BACnet messages between
them - a ReadProperty sent from network 1 to a device on network 2 crosses the
router, and the answer comes back. It also answers **ReadProperty** /
**WriteProperty** itself, edits a Group's member list with **AddListElement** /
**RemoveListElement**, and is discoverable via **Who-Is / I-Am**. It is the
series' example of a device with more than one Network Port, and of setting up
the stack's router.

**[Download a prebuilt binary](https://github.com/chipkin/BACnetProfileExample-B-RTR-CPP/releases)**
(Windows and Linux x64) - or build it yourself, see [Build](#build) below.

- **[TUTORIAL.md](TUTORIAL.md)** - how to extend this example and how to review
  it for conformance. Read it when you start turning this into your own device.
- **[docs/PICS.md](docs/PICS.md)** - the Protocol Implementation Conformance
  Statement: every object, every property, and who answers it.

> **Versions:** this document describes **example v1.2.1**, built and verified
> against **CAS BACnet Stack 6.0.23** (`6.x` @ `1e7dffe2b`), at
> **Protocol_Revision 30**, with the vendored `common/` helper at **v3.7.0**.
> Running the example prints all three - if what it prints disagrees with this
> line, trust the program and check `CHANGELOG.md`.

## What is the B-RTR (Router) profile?

**B-RTR (BACnet Router)**, defined in Annex L.7 of ANSI/ASHRAE 135 (the
Miscellaneous profiles), is a device that connects two or more BACnet networks
and passes messages between them. A BACnet internetwork is made of numbered
networks - a BACnet/IP subnet, an MS/TP trunk, a BACnet/SC hub - and a device
on one reaches a device on another only through a router: the request carries
the destination network number (DNET), the router sends it on to that network,
and the answer comes back the same way with the source network number (SNET)
added.

A B-RTR forwards those messages, and answers the network-layer messages that
let other devices find it and use it: **Who-Is-Router-To-Network** with
**I-Am-Router-To-Network**, and a message for a network it cannot reach with
**Reject-Message-To-Network** (NM-RC-B, clause 6). It is also a BACnet device
of its own: it answers **ReadProperty** and **WriteProperty**, and is found
with **Who-Is** and **Who-Has**. It does not have to support COV, alarming,
scheduling or trending, and this example implements none of them.

**The forwarding is the stack's job, not the application's.** You tell the
stack which network each Network Port is on (`BACnetStack_AddRouterPort`), any
network further away (`BACnetStack_AddRouterRoute`), and turn routing on
(`BACnetStack_SetRouterEnabled`). From then on the stack forwards, rejects,
re-broadcasts and answers the router queries itself, and keeps each Network
Port's `Routing_Table`.

More: [the B-RTR profile](https://bacnetstack.com/documentation/profiles/b-rtr/) on
bacnetstack.com, and [all the profiles](https://bacnetstack.com/profiles/).
How routing between ports works with the stack:
[routing between physical ports](https://bacnetstack.com/documentation/data-links/overview/#routing-between-physical-ports)
and the [routing API](https://bacnetstack.com/documentation/api-reference/routing/).

## The device this example creates

```
Device 389018  "Chipkin Example B-RTR"   (Vendor 389 - Chipkin Automation Systems)
    |
    +-- Analog Input  1       "Bronze"       Present_Value  21.5      (REAL, degrees Celsius; read-only)
    +-- Binary Input  1       "Emerald"      Present_Value  inactive  (0 = inactive / 1 = active; read-only)
    +-- Multi-State Input 1   "Hot Pink"     Present_Value  1         (state, 1..3; read-only)
    +-- Analog Output 1       "Chartreuse"   Present_Value  20.0      (REAL setpoint; WRITABLE, commandable)
    +-- Binary Output 1       "Fuchsia"      Present_Value  inactive  (0/1; WRITABLE, commandable)
    +-- Multi-State Output 1  "Indigo"       Present_Value  1         (state, 1..3; WRITABLE, commandable)
    +-- Group 1               "Olive"        List_Of_Group_Members  [Analog Input 1]  (AddListElement / RemoveListElement)
    +-- Network Port 1        "Vermilion"    BACnet/IP, network 1     (port A of the router)
    +-- Network Port 2        "Vermilion 2"  BACnet/IP, network 2     (port B of the router)
```

The three **input** objects and three **output** objects are the small
controller every example in this series carries; the router function needs
none of them. The **Group** gives AddListElement / RemoveListElement (DM-LM-B)
a list to edit. The **two Network Ports** - each with its own network number -
are the router. In [`main.cpp`](main.cpp) the router is section 2 (its two
networks), section 5 (announcing it) and the router steps in `main()`; sections
1, 3 and 4 are the controller. [TUTORIAL.md](TUTORIAL.md) explains how the two
ports and the router configuration fit together. Object names follow this
series' colour-naming convention.

## The scenario: a client on network 1 reads a device on network 2

What a B-RTR is for: a client on one BACnet network reaches a device on
another. The router joins **network 1** (Network Port 1, UDP `--port`, default
47808) and **network 2** (Network Port 2, UDP `--port2`, default 47809), both
BACnet/IP on the same host, told apart by UDP port:

```
client                 --- network 1 (UDP 47808) ---  Network Port 1 "Vermilion"
                                                           |  the router (Device 389018)
device on network 2    --- network 2 (UDP 47809) ---  Network Port 2 "Vermilion 2"
                                                           |
                                         (network 3: one hop beyond port 2, a demonstration route)
```

- A client on network 1 sends a ReadProperty addressed **DNET = 2, DADR = the
  device's address**. The router sends it on through Network Port 2 with
  SNET = 1 added; the device's answer comes back to the client with
  **SNET = 2** and the device's address in SADR.
- A **Who-Is for network 2** (DNET = 2) or for every network (DNET = 0xFFFF)
  is re-broadcast on network 2, so the client discovers the device across the
  router.
- A message for a network the router cannot reach (say 99) is answered with
  **Reject-Message-To-Network**, after the router has asked network 2 whether
  any other router knows it.
- **Who-Is-Router-To-Network** on either port is answered with the networks
  reachable through the router from that side: networks 2 and 3 on network 1,
  network 1 on network 2. At start-up the router announces the same lists
  (I-Am-Router-To-Network), each network's number (Network-Number-Is), and asks
  each network for other routers (Who-Is-Router-To-Network).

Network 3 is a static route (`BACnetStack_AddRouterRoute`) to show that API:
the router announces it and lists it in Network Port 2's `Routing_Table`, but
nothing in this example sits on it.

## What this example supports

The example implements the capabilities below: what the B-RTR profile
requires, plus two extras, marked as such, that the profile does not require.

### BIBBs (BACnet Interoperability Building Blocks)

| BIBB | Description | Supported |
|------|-------------|:---------:|
| [DS-RP-B](https://bacnetstack.com/documentation/bibbs/ds-rp-b/) | Data Sharing - ReadProperty - B | ✅ |
| [DS-WP-B](https://bacnetstack.com/documentation/bibbs/ds-wp-b/) | Data Sharing - WriteProperty - B | ✅ |
| [DM-DDB-B](https://bacnetstack.com/documentation/bibbs/dm-ddb-b/) | Device Management - Dynamic Device Binding - B | ✅ |
| [DM-DOB-B](https://bacnetstack.com/documentation/bibbs/dm-dob-b/) | Device Management - Dynamic Object Binding - B | ✅ |
| [NM-RC-B](https://bacnetstack.com/documentation/bibbs/nm-rc-b/) | Network Management - Router Configuration - B | ✅ forwards between networks 1 and 2 (one gap, see below) |
| [DM-LM-B](https://bacnetstack.com/documentation/bibbs/dm-lm-b/) | Device Management - List Manipulation - B (AddListElement/RemoveListElement) | ✅ on Group 1 - **beyond the B-RTR profile** |
| [DM-DCC-B](https://bacnetstack.com/documentation/bibbs/dm-dcc-b/) | Device Management - DeviceCommunicationControl - B (extra, not required by B-RTR) | ✅ |

The first five are the B-RTR BIBBs of ANSI/ASHRAE 135-2024 Annex L.7.
DM-LM-B is not part of the profile; the example adds it. ✅ here means
**proved by a Wire Test** ([Wire Tests](#wire-tests)). This example does not
implement alarming, scheduling, or trending.

The other extra, DM-DCC-B, lets a management station tell the device to stop and
resume initiating messages
([DeviceCommunicationControl](https://bacnetstack.com/documentation/using-the-stack/device-communication-control/)).
A B-RTR does not have to support it. Section 6 of [`main.cpp`](main.cpp) is all
of it, so you can drop it if your device does not want it.

One gap is outside this example, and is reported as `[KNOWN GAP]` on every
Wire Test run; [TODO.md](TODO.md) has the details: **the answer to
Who-Is-Router-To-Network is sent unicast.** Clause 6.4.2 says
I-Am-Router-To-Network shall always be sent with a broadcast MAC address; the
stack sends the answer to the requester only. The content - the networks
reachable through the router - is right.

### Services (executed / B-side)

| Service | Notes |
|---------|-------|
| ReadProperty (12) | Responds to property reads on both networks (DS-RP-B). |
| WriteProperty (15) | Accepts writes to the commandable outputs' Present_Value (DS-WP-B). |
| AddListElement (8) / RemoveListElement (9) | Edit Group 1's `List_Of_Group_Members` (DM-LM-B). |
| Who-Is / I-Am | Answers Who-Is with I-Am; broadcasts I-Am on start-up on BOTH networks (DM-DDB-B). |
| Who-Has / I-Have | Answers Who-Has with I-Have (DM-DOB-B). |
| DeviceCommunicationControl (17) | Stops/resumes initiating messages, with an optional password (DM-DCC-B, extra). |
| Forwarding | A message for network 2 arriving on network 1 (and back) is relayed, with SNET/SADR added (NM-RC-B). |
| Who-Is-Router-To-Network | Answered with I-Am-Router-To-Network listing the networks reachable through the router, excluding those behind the port it was asked on (NM-RC-B). |
| Reject-Message-To-Network | Sent to the originator of a message for a network the router cannot reach. |
| I-Am-Router-To-Network / Network-Number-Is | Broadcast on both ports at start-up (and I-Am-Router-To-Network on the `r` key), each port with its own list and number (NM-RC-B). |

More: the [routing API](https://bacnetstack.com/documentation/api-reference/routing/)
(router ports, routes and the network-layer messages) on bacnetstack.com.

### Object types

| Object type | Instance | Name | Access |
|-------------|:--------:|------|--------|
| Device | 389018 | Chipkin Example B-RTR | - |
| Analog Input | 1 | Bronze | read-only |
| Binary Input | 1 | Emerald | read-only |
| Multi-State Input | 1 | Hot Pink | read-only |
| Analog Output | 1 | Chartreuse | writable (commandable) |
| Binary Output | 1 | Fuchsia | writable (commandable) |
| Multi-State Output | 1 | Indigo | writable (commandable) |
| Group | 1 | Olive | `List_Of_Group_Members` editable with AddListElement / RemoveListElement |
| Network Port | 1 | Vermilion | network 1 |
| Network Port | 2 | Vermilion 2 | network 2 |

Every required property of every object, and who answers it, is in
[docs/PICS.md](docs/PICS.md). A device with two data links has two Network
Port objects: [Network Port objects](https://bacnetstack.com/documentation/data-links/network-port/)
on bacnetstack.com.

## Requires the CAS BACnet Stack (licensed product)

This example **builds against the CAS BACnet Stack, which is a commercial Chipkin
product** - it is not free or open source, and there is no public/trial build.
The stack is referenced here as the **private** git submodule
`submodules/cas-bacnet-stack`; you can only fetch and build it once you have a CAS
BACnet Stack license and access to that repository.

**To get the CAS BACnet Stack (and access to build this example), contact
Chipkin:** <https://store.chipkin.com/services/stacks/bacnet-stack> or
sales@chipkin.com.

You do not need a stack licence to *read* this example, or to run a
[prebuilt release binary](https://github.com/chipkin/BACnetProfileExample-B-RTR-CPP/releases).
The licence is what lets you *build* it - that is the part the stack submodule
gates.

## What's in this repository

This is a **self-contained** project. It ships:

- `main.cpp` - the example device.
- `common/` - the shared helper (UDP, callbacks, CLI, keyboard) vendored in.
- `CMakeLists.txt` - the build, the same on Windows, Linux, and macOS.
- `docs/PICS.md` - the conformance statement.
- `TODO.md` - known gaps and open limits.
- `tests/` - the [Wire Tests](#wire-tests) that prove the router forwards,
  rejects, announces and answers (see its README), and `wiretest/` - the
  series' shared Python harness they are written against (vendored, like
  `common/`).
- `submodules/cas-bacnet-stack/` - the **CAS BACnet Stack as a git submodule**
  (private; requires a license - see above). Its sources are compiled into the
  executable, so there is no library or DLL to build, ship, or install.

## Prerequisites

- A C++17 compiler (MSVC, GCC, or Clang).
- CMake >= 3.15.
- Git (to fetch the stack submodule).
- Python 3 (standard library only) - only to run the Wire Tests.

### Windows

- **C++ compiler** - install
  [Visual Studio Community](https://visualstudio.microsoft.com/downloads/)
  (free) and select the **"Desktop development with C++"** workload.
- **CMake** - from <https://cmake.org/download/>, or `winget install Kitware.CMake`.

### Linux / macOS

- Debian/Ubuntu: `sudo apt install build-essential cmake git python3`
- macOS: `xcode-select --install` and `brew install cmake`

## Build

CMake only, and the same two commands on every platform:

```bash
git clone --recursive https://github.com/chipkin/BACnetProfileExample-B-RTR-CPP.git
cd BACnetProfileExample-B-RTR-CPP

cmake -B build -S .
cmake --build build --config Release
```

Already cloned without `--recursive`? Run `git submodule update --init --recursive`
first - the build needs the stack submodule.

> **The first build takes a few minutes** - it compiles the entire CAS BACnet
> Stack (~600 source files) into the executable. Rebuilds after that are
> incremental and take seconds.

If your CAS BACnet Stack lives somewhere other than the bundled submodule, point
CMake at it: `cmake -B build -S . -D CAS_STACK_DIR=/path/to/cas-bacnet-stack`.

More: [Building the examples](https://bacnetstack.com/documentation/getting-started/building-the-examples/)
and [stack presets](https://bacnetstack.com/documentation/configuration/presets/)
on bacnetstack.com. This example builds with the stack's default options. For a
smaller build, the `STACK_OPTION_PROFILE_B_RTR` preset turns on routing between
data links and the router configuration messages, but not list manipulation
(AddListElement / RemoveListElement), which this example also uses: define
`STACK_OPTION_DM_LM_LIST_MANIPULATION` as well, and choose its object types
(Analog, Binary and Multi-State Input and Output, and Group) yourself.

## Run

```bash
# Linux / macOS
./build/BACnetExampleBRTR --port 47808 --port2 47809

# Windows
.\build\Release\BACnetExampleBRTR.exe --port 47808 --port2 47809
```

Expected output:

```
BACnet B-RTR (Router) Example - C++ v1.2.1
CAS BACnet Stack version: 6.0.23.0
Common helper (common/) version: 3.7.0
FYI: Listening for BACnet/IP on UDP port 47808 (Network Port 1).
FYI: Listening for BACnet/IP on UDP port 47809 (Network Port 2).
TX 21 bytes to 192.168.3.255:47808 (broadcast) (Network Port 1) - Unconfirmed: I-Am
TX 21 bytes to 192.168.3.255:47809 (broadcast) (Network Port 2) - Unconfirmed: I-Am
TX 10 bytes to 192.168.3.255:47808 (broadcast) (Network Port 1) - Network-Layer-Message: Network-Number-Is
TX 10 bytes to 192.168.3.255:47809 (broadcast) (Network Port 2) - Network-Layer-Message: Network-Number-Is
TX 7 bytes to 192.168.3.255:47808 (broadcast) (Network Port 1) - Network-Layer-Message: Who-Is-Router-To-Network
TX 7 bytes to 192.168.3.255:47809 (broadcast) (Network Port 2) - Network-Layer-Message: Who-Is-Router-To-Network
FYI: Device 389018 ("Chipkin Example B-RTR") ready. Vendor ID 389. Routing network 1 (Vermilion, UDP 47808) <-> network 2 (Vermilion 2, UDP 47809). Press 'h' for help.
TX 11 bytes to 192.168.3.255:47808 (broadcast) (Network Port 1) - Network-Layer-Message: I-Am-Router-To-Network
TX 9 bytes to 192.168.3.255:47809 (broadcast) (Network Port 2) - Network-Layer-Message: I-Am-Router-To-Network
```

The two I-Am-Router-To-Network lines after `ready` are the stack's own
start-up announcement, sent on the first `BACnetStack_Tick()` - networks 2 and
3 on Network Port 1, network 1 on Network Port 2.

The device listens on UDP **47808** and **47809** by default. Allow both ports
through your firewall.

> **A few red `Error:` lines at start-up are expected and are not your bug** -
> both ports hearing their own broadcasts, and a one-time BACnet/SC UUID
> notice. [TUTORIAL.md](TUTORIAL.md#troubleshooting) explains them. More: [Troubleshooting](https://bacnetstack.com/documentation/getting-started/troubleshooting/)
> and [debug logging](https://bacnetstack.com/documentation/using-the-stack/debug-logging/)
> on bacnetstack.com.

### Command-line options

| Option | Default | Meaning |
|--------|---------|---------|
| `--port <n>` | `47808` | UDP port for Network Port 1 (Vermilion). |
| `--port2 <n>` | `--port + 1` | UDP port for Network Port 2 (Vermilion 2). Must differ from `--port`. |
| `--deviceID <n>` | `389018` | The device's BACnet instance number. |
| `--deviceName <text>` | `Chipkin Example B-RTR` | The Device object's `Object_Name`: 1..255 bytes, no control characters. It must be unique across the BACnet internetwork, so give every unit its own - BACnet requires it to be configurable, like the instance. An invalid value prints a warning and keeps the default. |
| `--dcc-password <string>` | `""` (none) | The password DeviceCommunicationControl requires. Empty accepts any request. It crosses the wire in plaintext: a guard against accidents, not security. |
| `--xml` | off | Print every RX/TX BACnet message as an indented XML block instead of the one-line summary. Very verbose; for protocol debugging. |
| `--help`, `-h` | - | Show usage and exit. |
| `--version` | - | Print the example, stack, and `common/` helper versions, then exit. |

### Interactive commands

| Key | Action |
|-----|--------|
| `h` | Show the version information and this command list. |
| `q` | Quit. |
| up arrow | Increase Analog Input 1 (`Bronze`) by 1.1. |
| down arrow | Decrease Analog Input 1 (`Bronze`) by 1.1. |
| `r` | Re-send I-Am-Router-To-Network on both ports now. |

## Verify

With a BACnet client such as the
[CAS BACnet Explorer](https://store.chipkin.com/products/tools/cas-bacnet-explorer):

1. ReadProperty of Device `Object_Name` directly against each port
   (`47808`, `47809`) returns `"Chipkin Example B-RTR"`.
2. Network Port 1 `Network_Number` = `1`, Network Port 2 = `2`, both
   `Network_Number_Quality` = `configured`.
3. WriteProperty Analog Output 1 `Present_Value` = `25.5` at priority 8;
   re-read confirms `25.5`.
4. Run any BACnet/IP device on its own UDP port (another example from the
   series will do), and from network 1 read its `Object_Name` addressed
   DNET = 2, DADR = its IP address and UDP port. A client that discovers
   devices by a Who-Is for network 2 (or a global Who-Is) finds it through the
   router: the router re-broadcasts the Who-Is on network 2. The device must
   hear network 2's broadcasts - on one host, that means sharing Network Port
   2's UDP port, which a real BACnet/IP device on its own host simply does.
5. **DeviceCommunicationControl** (the extra) `disable-initiation` -> accepted;
   the device still answers reads. (The plain `disable` is answered
   `service-request-denied` at Protocol_Revision >= 20 - a deprecation the
   stack applies, not a quirk of this example.)

For a property-by-property review against the conformance statement, see
[TUTORIAL.md](TUTORIAL.md).

## Wire Tests

The **Wire Tests** are the checks above, automated: Python scripts that start the
example and act as a BACnet client, talking to it over BACnet/IP (UDP) from
outside, as a real controller would. The device on network 2 is simulated in
Python by the tests (device 389001), never another example's binary. Python 3
standard library only:

```bash
python3 tests/run_wire_tests.py --exe build/BACnetExampleBRTR          # Linux/macOS
python tests\run_wire_tests.py --exe build\Release\BACnetExampleBRTR.exe   # Windows
```

It ends with `ALL WIRE TESTS PASSED` (exit 0). On Windows the three scripts
that capture the router's broadcasts are reported as `SKIP` (Windows refuses
the second socket on the router's UDP port that capturing needs); run them on
Linux or macOS. [tests/README.md](tests/README.md) has every check, and the
record of each one failing when its feature is removed.

| Script | What it proves |
|---|---|
| `discovery_test.py` | Discovery the way a client does it: Who-Is, then every property of every one of the router's ten objects, both Network Ports and the Group included, reads as a value. |
| `configuration_test.py` | `--deviceID` and `--deviceName` set the Device's instance and Object_Name at start-up; an invalid name keeps the default; `--help` lists exactly the options the router reads. |
| `routing_test.py` | **What a B-RTR is for.** A ReadProperty from network 1 for the device on network 2 crosses the router, and the ComplexACK comes back with SNET = 2; a message for an unknown network gets Reject-Message-To-Network, after a Who-Is-Router-To-Network search on network 2. (Linux/macOS) |
| `broadcast_forwarding_test.py` | Discovery across the router: a Who-Is with DNET = 2 or DNET = 0xFFFF is re-broadcast on network 2, and the device's I-Am comes back to network 1. (Linux/macOS) |
| `router_discovery_test.py` | The start-up I-Am-Router-To-Network and Network-Number-Is on each port, both ports' `Network_Number`, and Who-Is-Router-To-Network answered on both ports. (Linux/macOS) |
| `routing_table_test.py` | Each Network Port's `Routing_Table` lists only the networks reached through a router beyond that port; a Network-Number-Is is attributed to the port it arrived on. |
| `list_element_test.py` | AddListElement / RemoveListElement edit the Group's `List_Of_Group_Members` (DM-LM-B). |
| `dcc_test.py` | **The extra, DM-DCC-B.** Started with `--dcc-password`: a wrong or missing password is refused with `password-failure`, the deprecated `disable` with `service-request-denied`; `disable-initiation` and `enable` with the right password are accepted, and the router keeps answering reads and Who-Is. Started without it, no password is needed. |

`[KNOWN GAP]` lines are the items in [TODO.md](TODO.md): reported on every run,
not counted as failures.


## The BACnet profile example series

<!-- PROFILE-TABLE:BEGIN (the same table is in every example repository: change them all together) -->
There is one example repository per standardized device profile in ASHRAE 135-2024 Annex L. An example marked ⛔ is blocked: the stack cannot yet perform that profile's function through its public API, and the example's README says what it does today. Pick the profile your device claims, then the language you build in. "Ask" means the example hasn't been built yet for that language - [contact Chipkin](https://store.chipkin.com/contact-us) if you need one.

### Controllers (Annex L.4)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-SS**](https://bacnetstack.com/documentation/profiles/b-ss/) Smart Sensor | [B-SS-CPP](https://github.com/chipkin/BACnetProfileExample-B-SS-CPP) | [B-SS-Node](https://github.com/chipkin/BACnetProfileExample-B-SS-Node) | [B-SS-CS](https://github.com/chipkin/BACnetProfileExample-B-SS-CS) | [B-SS-Rust](https://github.com/chipkin/BACnetProfileExample-B-SS-Rust) | [B-SS-Python](https://github.com/chipkin/BACnetProfileExample-B-SS-Python) | [B-SS-Go](https://github.com/chipkin/BACnetProfileExample-B-SS-Go) |
| [**B-SA**](https://bacnetstack.com/documentation/profiles/b-sa/) Smart Actuator | [B-SA-CPP](https://github.com/chipkin/BACnetProfileExample-B-SA-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-ASC**](https://bacnetstack.com/documentation/profiles/b-asc/) Application Specific Controller | [B-ASC-CPP](https://github.com/chipkin/BACnetProfileExample-B-ASC-CPP) | [B-ASC-Node](https://github.com/chipkin/BACnetProfileExample-B-ASC-Node) | Ask | Ask | Ask | Ask |
| [**B-AAC**](https://bacnetstack.com/documentation/profiles/b-aac/) Advanced Application Controller | [B-AAC-CPP](https://github.com/chipkin/BACnetProfileExample-B-AAC-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-BC**](https://bacnetstack.com/documentation/profiles/b-bc/) Building Controller | [B-BC-CPP](https://github.com/chipkin/BACnetProfileExample-B-BC-CPP) | Ask | Ask | Ask | Ask | Ask |

### Life safety controllers (Annex L.5)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-LSC**](https://bacnetstack.com/documentation/profiles/b-lsc/) Life Safety Controller | [B-LSC-CPP](https://github.com/chipkin/BACnetProfileExample-B-LSC-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-ALSC**](https://bacnetstack.com/documentation/profiles/b-alsc/) Advanced Life Safety Controller | [B-ALSC-CPP](https://github.com/chipkin/BACnetProfileExample-B-ALSC-CPP) | Ask | Ask | Ask | Ask | Ask |

### Access control controllers (Annex L.6)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-ACC**](https://bacnetstack.com/documentation/profiles/b-acc/) Access Control Controller | [B-ACC-CPP](https://github.com/chipkin/BACnetProfileExample-B-ACC-CPP) ⛔ blocked on stack #2150, #2044 | Ask | Ask | Ask | Ask | Ask |
| [**B-AACC**](https://bacnetstack.com/documentation/profiles/b-aacc/) Advanced Access Control Controller | [B-AACC-CPP](https://github.com/chipkin/BACnetProfileExample-B-AACC-CPP) ⛔ blocked on stack #2150, #2044 | Ask | Ask | Ask | Ask | Ask |

### Lighting controllers (Annex L.11)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-LD**](https://bacnetstack.com/documentation/profiles/b-ld/) Lighting Device | [B-LD-CPP](https://github.com/chipkin/BACnetProfileExample-B-LD-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-LS**](https://bacnetstack.com/documentation/profiles/b-ls/) Lighting Supervisor | [B-LS-CPP](https://github.com/chipkin/BACnetProfileExample-B-LS-CPP) | Ask | Ask | Ask | Ask | Ask |

### Elevator controllers (Annex L.13)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-EM**](https://bacnetstack.com/documentation/profiles/b-em/) Elevator Monitor | [B-EM-CPP](https://github.com/chipkin/BACnetProfileExample-B-EM-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-EC**](https://bacnetstack.com/documentation/profiles/b-ec/) Elevator Controller | [B-EC-CPP](https://github.com/chipkin/BACnetProfileExample-B-EC-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-AEC**](https://bacnetstack.com/documentation/profiles/b-aec/) Advanced Elevator Controller | [B-AEC-CPP](https://github.com/chipkin/BACnetProfileExample-B-AEC-CPP) | Ask | Ask | Ask | Ask | Ask |

### Authentication and authorization (Annex L.14)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-AS**](https://bacnetstack.com/documentation/profiles/b-as/) Authorization Server | [B-AS-CPP](https://github.com/chipkin/BACnetProfileExample-B-AS-CPP) ⛔ blocked on stack #2043 | Ask | Ask | Ask | Ask | Ask |

### Miscellaneous (Annex L.7, combinable with any one family)

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-BBMD**](https://bacnetstack.com/documentation/profiles/b-bbmd/) Broadcast Management Device | [B-BBMD-CPP](https://github.com/chipkin/BACnetProfileExample-B-BBMD-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-ACDC**](https://bacnetstack.com/documentation/profiles/b-acdc/) Access Control Door Controller | [B-ACDC-CPP](https://github.com/chipkin/BACnetProfileExample-B-ACDC-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-ACCR**](https://bacnetstack.com/documentation/profiles/b-accr/) Access Control Credential Reader | [B-ACCR-CPP](https://github.com/chipkin/BACnetProfileExample-B-ACCR-CPP) ⛔ blocked on stack #3934 | Ask | Ask | Ask | Ask | Ask |
| [**B-RTR**](https://bacnetstack.com/documentation/profiles/b-rtr/) Router | [B-RTR-CPP](https://github.com/chipkin/BACnetProfileExample-B-RTR-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-GW**](https://bacnetstack.com/documentation/profiles/b-gw/) Gateway | [B-GW-CPP](https://github.com/chipkin/BACnetProfileExample-B-GW-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-DAP**](https://bacnetstack.com/documentation/profiles/b-dap/) Device Address Proxy | [B-DAP-CPP](https://github.com/chipkin/BACnetProfileExample-B-DAP-CPP) ⛔ blocked on stack #2032 | Ask | Ask | Ask | Ask | Ask |
| [**B-SCHUB**](https://bacnetstack.com/documentation/profiles/b-schub/) BACnet/SC Hub | [B-SCHUB-CPP](https://github.com/chipkin/BACnetProfileExample-B-SCHUB-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-GENERAL**](https://bacnetstack.com/documentation/profiles/b-general/) General device (Annex L.8) | *(satisfied by every example above)* | — | — | — | — | — |

### Operator interfaces and workstations (Annex L.1–L.3, L.9–L.10, L.12)

Client-side profiles.

| Profile | C++ | Node.js | C# | Rust | Python | Go |
|---|---|---|---|---|---|---|
| [**B-OD**](https://bacnetstack.com/documentation/profiles/b-od/) Operator Display | [B-OD-CPP](https://github.com/chipkin/BACnetProfileExample-B-OD-CPP) | Ask | Ask | Ask | Ask | Ask |
| [**B-OWS**](https://bacnetstack.com/documentation/profiles/b-ows/) Operator Workstation | planned | — | — | — | — | — |
| [**B-AWS**](https://bacnetstack.com/documentation/profiles/b-aws/) Advanced Operator Workstation | planned | — | — | — | — | — |
| [**B-XAWS**](https://bacnetstack.com/documentation/profiles/b-xaws/) Extended Advanced Operator Workstation | planned | — | — | — | — | — |
| [**B-LSAP**](https://bacnetstack.com/documentation/profiles/b-lsap/) Life Safety Annunciator Panel | planned | — | — | — | — | — |
| [**B-LSWS**](https://bacnetstack.com/documentation/profiles/b-lsws/) Life Safety Workstation | planned | — | — | — | — | — |
| [**B-ALSWS**](https://bacnetstack.com/documentation/profiles/b-alsws/) Advanced Life Safety Workstation | planned | — | — | — | — | — |
| [**B-ACSD**](https://bacnetstack.com/documentation/profiles/b-acsd/) Access Control Security Display | planned | — | — | — | — | — |
| [**B-ACWS**](https://bacnetstack.com/documentation/profiles/b-acws/) Access Control Workstation | planned | — | — | — | — | — |
| [**B-AACWS**](https://bacnetstack.com/documentation/profiles/b-aacws/) Advanced Access Control Workstation | planned | — | — | — | — | — |
| [**B-LOD**](https://bacnetstack.com/documentation/profiles/b-lod/) Lighting Operator Display | planned | — | — | — | — | — |
| [**B-ALWS**](https://bacnetstack.com/documentation/profiles/b-alws/) Advanced Lighting Workstation | planned | — | — | — | — | — |
| [**B-LCS**](https://bacnetstack.com/documentation/profiles/b-lcs/) Lighting Control Station | planned | — | — | — | — | — |
| [**B-ALCS**](https://bacnetstack.com/documentation/profiles/b-alcs/) Advanced Lighting Control Station | planned | — | — | — | — | — |
| [**B-ED**](https://bacnetstack.com/documentation/profiles/b-ed/) Elevator Display | planned | — | — | — | — | — |
| [**B-EWS**](https://bacnetstack.com/documentation/profiles/b-ews/) Elevator Workstation | planned | — | — | — | — | — |
| [**B-AEWS**](https://bacnetstack.com/documentation/profiles/b-aews/) Advanced Elevator Workstation | planned | — | — | — | — | — |

⛔ = Blocked Example (blocked on the named stack gap). "Ask" = not yet built for that language; contact Chipkin if you need it. Profile definitions: ANSI/ASHRAE 135-2024 Annex L, and each profile's page on <https://bacnetstack.com/profiles/>. BIBB definitions: Annex K. Get the stack: <https://store.chipkin.com/services/stacks/bacnet-stack>.
<!-- PROFILE-TABLE:END -->

## References

- **ANSI/ASHRAE Standard 135** (BACnet) - the protocol standard. Object model
  (Clause 12), services (Clause 15), routers (Clause 6.6), BACnet/IP (Annex J),
  device profiles (Annex L). Purchase / preview via the
  [ASHRAE store](https://www.ashrae.org/technical-resources/standards-and-guidelines).
- **What is BACnet?** - the BACnet primer:
  <https://bacnetstack.com/documentation/getting-started/bacnet-primer/>.
- **CAS BACnet Stack documentation** - <https://bacnetstack.com/documentation/>.
- **CAS BACnet Stack** - product page:
  <https://store.chipkin.com/services/stacks/bacnet-stack>.
- **A BACnet client for testing this device** - the
  [CAS BACnet Explorer](https://store.chipkin.com/products/tools/cas-bacnet-explorer).
- **Shared helper used by this example** - [`common/README.md`](common/README.md).

See also [TUTORIAL.md](TUTORIAL.md), [docs/PICS.md](docs/PICS.md),
[CHANGELOG.md](CHANGELOG.md) and [TODO.md](TODO.md) (known gaps).
