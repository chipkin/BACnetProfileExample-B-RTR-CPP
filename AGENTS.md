# AGENTS.md

Guidance for AI coding agents working in this repository. See
<https://agents.md/> for the format. Human contributors should read
[README.md](README.md) first, then [TUTORIAL.md](TUTORIAL.md).

## What this project is

A **tutorial** C++ example that implements the BACnet **B-RTR (Router)** device
profile using the CAS BACnet Stack. It is one of a series - one git repo per
BACnet profile: a small controller device with two Network Ports and physical
inter-datalink routing between them. It is the series' example of a device
with more than one Network Port, and of the stack's router configuration.
The top priority is that the code reads like a tutorial a
customer can learn from and copy-paste. Favour clarity over cleverness.

## Layout

This repository is self-contained:

- `main.cpp` - the example device.
- `common/` - the shared helper (UDP, callbacks, CLI, keyboard) vendored in.
- `README.md` - what this example is. Keep it short and about THIS example only.
- `TUTORIAL.md` - how to extend and review the example: adding objects, the
  two Network Ports and the router configuration, who serves which property, and
  troubleshooting. Long-form material that would bloat the README belongs
  here.
- `docs/PICS.md` - the Protocol Implementation Conformance Statement. Its
  objects-and-properties section is GENERATED from `docs/objects.json`; do not
  hand-edit between the `OBJECTS-PROPERTIES` markers.
- `docs/objects.json` - the input to that generator. Update it in the same change
  as any `main.cpp` change that adds an object or a `GetProperty*` branch. It
  now includes the Device object as its first entry.
- `TODO.md` - the router gaps that live outside this example (in the stack or
  in `common/`). Read before touching router behaviour.
- `tests/` - this example's Wire Tests: forwarding across the router to a
  Python-simulated device on network 2, Reject-Message-To-Network, Who-Is-Router-To-Network,
  the start-up announcements, AddListElement/RemoveListElement on the
  Group, and DeviceCommunicationControl. `tests/run_wire_tests.py` runs them all. See `tests/README.md`.
- `wiretest/` - the series' shared Python test harness (BACnet/IP client, BVLL /
  NPDU / APDU codec, process control, `SimulatedDevice`). **Vendored like
  `common/`**: no B-RTR specifics in it; B-RTR's cases live in `tests/`. Change
  it with a `WIRETEST_VERSION` bump and a `wiretest/CHANGELOG.md` entry, then
  copy it to every example that vendors it.
- `submodules/cas-bacnet-stack/` - the **CAS BACnet Stack** as a git submodule
  (private; compiled from source). After cloning, run
  `git submodule update --init --recursive`.

The `PROFILE-TABLE` block in README.md is also generated, from the example-series
repository's `docs/profile-table.md`. Edit it there, not here.

## Build

Plain CMake, identical on every platform, in the adapter's default SOURCE mode
(the stack's sources are compiled into the executable - no prebuilt library, no
DLL, no per-platform pre-step):

```bash
git submodule update --init --recursive   # once, if not cloned with --recursive
cmake -B build -S .
cmake --build build --config Release
```

The first build compiles the whole stack (~600 files) and takes a few minutes;
rebuilds after that are incremental and fast. Use `-D CAS_STACK_DIR=...` only if
your stack lives outside the bundled submodule. Do not reintroduce a link-mode
flag or a series-root build script into the documented build: a customer
downloads this repository on its own and must be able to build it with the two
commands above.

## Run

```bash
./build/BACnetExampleBRTR [--port 47808] [--port2 47809] [--deviceID 389018] [--deviceName "Chipkin Example B-RTR"] [--dcc-password <string>] [--xml]   # Linux/macOS
.\build\Release\BACnetExampleBRTR.exe [same options]   # Windows
```

Interactive keys while running: `h` help, `q` quit, up/down nudge Analog Input 1,
`r` re-send I-Am-Router-To-Network on both ports.

## Conventions

- Device is named "Chipkin Example B-RTR"; objects use the series' colour names; vendor id 389.
- Implement **only** the services and objects the B-RTR profile requires - but
  expose **every required property** of each object for Protocol_Revision 30
  (the stack default at the pin - never set it). The exceptions are DM-LM-B on
  the Group and DM-DCC-B (DeviceCommunicationControl, `main.cpp` section 6), an
  extra every example in the series carries; README and PICS mark them as
  beyond the B-RTR profile.
- Outputs are **commandable**: store the 16-slot `Priority_Array` +
  `Relinquish_Default` in the app (the `Commandable` struct); let the stack
  resolve `Present_Value`. Writes land via the `SetProperty*` callbacks (value)
  and `SetPropertyNull` (relinquish). This part is unchanged from B-SA/B-ASC.
- **Two Network Ports, two UDP sockets.** Use
  `CASExampleHelper::SetupUDP(port, networkPortInstance)` /
  `SendIAm(deviceInstance, networkPortInstance)` - never
  reach for a second, separate socket implementation. The shared receive/send
  callbacks already dispatch on `networkPortInstance`.
- **Router setup.** `BACnetStack_AddRouterPort`'s `networkType`
  parameter is the stack's own datalink type (0 = BACnet/IP), NOT the Network Port object's `Network_Type` property
  (`NETWORK_PORT_NETWORK_TYPE_IPV4 = 5`). Mixing them up fails with "unknown
  network type" - see `ROUTER_NETWORK_TYPE_IP` in `main.cpp`.
- **Each Network Port has its own `Network_Number`.** That is what gives each
  port its own BACnet/IP datalink inside the stack, and so what makes
  forwarding between two BACnet/IP ports work. Two ports with one number do
  not forward (`tests/routing_test.py` fails).
- **Announce per port.** `AnnounceRouterToBothNetworks` passes each port an
  explicit network list (cl. 6.6.2: every reachable network except those
  reached through that port). `BACnetStack_SendIAmRouterToNetwork` with
  `NULL, 0` announces every port's own network on every port, which is wrong
  for this purpose.
- **`Routing_Table` is the stack's.** While routing is enabled the stack
  enables it on every Network Port and fills it per port from
  `AddRouterPort` / `AddRouterRoute` (cl. 12.56.62, stack #2511);
  `tests/routing_table_test.py` pins its content. Do not serve or enable it
  from `main.cpp`.
- **Do not claim what the tests do not show.** Unicast forwarding, the reject
  and the search before it, forwarded remote/global broadcasts (Who-Is
  discovery across the router), Who-Is-Router-To-Network and the start-up
  announcements are wire-tested. The start-up I-Am-Router-To-Network is the
  stack's own and reaches the wire only because `common/` sends a
  length-0 connection string as a broadcast - do not reintroduce a
  `HelperSendMessage` that refuses it. When a `[KNOWN GAP]` line in
  the tests turns into `[GAP CLOSED]`, update `TODO.md`, `docs/PICS.md`
  section 9 and README together, and make the gap a counted check.
- Every `GetProperty*` callback ends with `uint32_t* errorCode`. Leave it alone
  on a catch-all decline (the stack's decline-and-fabricate default answers
  required properties this app does not serve); set it only where this device
  knows the read is wrong (`State_Text` out of range is the one case here).
- Match the surrounding code style: `const`-correct parameters, check every stack
  return value, keep `main.cpp` linear and well-commented.
- The `CHANGE ALL OF THIS BEFORE YOU SHIP` block in `main.cpp` carries a
  per-constant comment on what to change it to (vendor ID, device name/
  uniqueness, model, description, versions, device instance, and the two
  network numbers). Keep those comments in sync with `docs/PICS.md` section 1
  if the placeholder values change.
- **Never edit `common/` in this repo alone** - it is a vendored copy shared by
  every example in the series, with its own version (`COMMON_VERSION`) and
  changelog (`common/CHANGELOG.md`). To change it: edit it in
  `BACnetProfileExample-B-SS-CPP` (the source of truth) on a branch, bump the
  version, add a changelog entry, open a PR there, merge, THEN re-copy
  `common/` into every example repository including this one.

## How to verify a change

Run the Wire Tests (Linux/macOS, Python 3 standard library only; the device
on network 2 is Python-simulated, never another example's binary):

```bash
python3 tests/run_wire_tests.py --exe build/BACnetExampleBRTR
```

Record the result line in the commit message. Commits stay local (SWS-Chipkin);
do not push or open a PR without the owner asking.

Each exits 0 only when every check passes; `[KNOWN GAP]` lines are reported
but not counted (see Conventions). A new check must be shown to FAIL with the
feature removed before it is trusted. Then, by hand:

1. Build, then run one instance with `--port`/`--port2` on clear UDP ports.
2. With a BACnet client (e.g. bacpypes3 or CAS BACnet Explorer), send
   **Who-Is** on EACH port and confirm **I-Am** from the device instance on
   both.
3. **ReadProperty** every required property of every object (both Network
   Ports too) directly against each port and confirm the values; confirm
   `Protocol_Revision` is 30.
4. **WriteProperty** a commandable output's `Present_Value` at a priority,
   re-read it, then write NULL to relinquish.
5. **Router announcement**: press `r` and confirm `I-Am-Router-To-Network` is
   sent on both ports (TX log lines), each with its own network list.
6. If you changed the objects or their properties, regenerate `docs/PICS.md`
   (`python tools/gen-objects-properties.py BACnetProfileExample-B-RTR-CPP` from
   the series root) and confirm no row comes out flagged with ⚠.

## Where the code came from

Copy-source bookkeeping, kept here rather than in the customer-facing files
(`main.cpp`, README, TUTORIAL, PICS): `main.cpp` started from B-ASC-CPP (the
Application Specific Controller) minus DeviceCommunicationControl (added back
later as the series' DM-DCC-B extra, from B-SS-CPP), plus a
second Network Port, physical routing and the Group object for DM-LM-B. It was
the first example in the series with more than one Network Port. Object names and the device instance
389018 come from the series' colour table (`docs/colour-table.md` in the
example-series repository). `tests/discovery_test.py` is the series' discovery
test from B-SS-CPP. The multi-port `SetupUDP` / `SendIAm` overloads arrived in
`common/` 2.3.0, the `r` key in 2.4.0, and the broadcast of a length-0
connection string in 3.2.0.

## Releasing

Bump `APP_VERSION` in `main.cpp` and add an entry to [CHANGELOG.md](CHANGELOG.md),
then tag `vX.Y.Z`. The GitHub Actions workflow builds and publishes the release.

## License

See [LICENSE](LICENSE). The CAS BACnet Stack is a separate, commercially
licensed product and is not covered by it.
