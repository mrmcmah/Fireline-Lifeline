# Wildfire-Mesh-GPS-Node

A wearable LoRa mesh node that tracks wildland firefighters' GPS position and
temperature, relays that telemetry hop-by-hop across a mesh of other nodes, and
delivers it to a MeshStick base node on the vehicle that puts everyone on a TAK map
(FreeTAKServer / Webmap / ATAK). The whole pipeline runs on local hardware, so
crews keep situational awareness on-scene even with no cell or internet
coverage.

## System overview

```
Wearable node (GPS + temp sensor, LoRa + BLE)  ◀── mesh peers ──▶  Wearable node
        │  LoRa mesh (multi-hop, 915 MHz)
        ▼
Base node — MeshStick, USB into the bridge machine (on the vehicle)
        │
        ▼
CoT bridge  →  FreeTAKServer (local)  →  Webmap / ATAK / remote WFTAK relay
```

- **Wearable node** — ESP32-S3 with an Ebyte E22-900M22S (SX1262) LoRa module,
  a u-blox MAX-M10S GPS and a temperature sensor, powered by an AA cell or
  Li-ion with on-board charging over USB-C.
- **Base node** — a MeshStick, an off-the-shelf USB
  LoRa radio plugged into the bridge machine and driven by `meshtasticd`
  (Meshtastic running on Linux). The CoT bridge reads mesh traffic from
  meshtasticd and feeds FreeTAKServer.
  No custom base-station hardware is needed.
- **Fallback** — any phone can pair over BLE to the node someone is wearing and
  use the Meshtastic app to see the mesh, even if the gateway is down.

See [docs/software_stack.md](docs/software_stack.md) for the full
architecture, setup steps and failure-mode analysis.

## Repository layout

```
base_station/
  docs/fts_system_plan.md  How to stand up and run FreeTAKServer on the base station
docs/
  software_stack.md     Software architecture, TAK integration, resilience plan
  bom/                  Bills of materials and power budgets (.xlsx)
  diagrams/             System and interconnection diagrams (.svg)
  meeting_notes/        Stakeholder meetings (DNR, French firefighters)
  proposal_docs/        Project proposal, spec and background
hardware/
  wearable-node/        KiCad project for the wearable PCB (hierarchical sheets:
                        Processor, LoRa, GPS, Sensors, PowerSupply, USB, Indicators)
  libraries/            Shared KiCad symbols, footprints and 3D models
interface/              C header interfaces for node firmware modules
  archive-premerger/    Older headers kept for reference
```

## Hardware

The wearable node is a custom KiCad project under
[hardware/wearable-node/](hardware/wearable-node/). The base node is an
off-the-shelf MeshStick, so there is no custom base-station board. Parts
that aren't in KiCad's built-in libraries (the E22-900M22S LoRa module, battery holders, the
USB-C receptacle, the battery charger and the antenna model) live in a shared
library. To link it into a project, follow
[hardware/libraries/README.md](hardware/libraries/README.md). It uses
`${KIPRJMOD}`-relative paths, so it works after a fresh clone.

Current BOMs and power budgets are in [docs/bom/](docs/bom/). Superseded
versions are in `docs/bom/archive/`.

## Firmware interfaces

[interface/](interface/) defines the C APIs for the wearable node's firmware
modules:

| Header | Module | Bus |
|---|---|---|
| [gps_interface.h](interface/gps_interface.h) | u-blox MAX-M10S GPS: fix, HDOP, satellite count, staleness | UART, 9600 baud |
| [lora_interface.h](interface/lora_interface.h) | SX1262 radio: send, receive, RSSI/SNR, multi-hop relay | SPI, 915 MHz |
| [temp_sensor.h](interface/temp_sensor.h) | MCP9808 temperature sensor, plus a repeatability test | I2C (0x18) |
| [packet.h](interface/packet.h) | Mesh packet format (telemetry, relay, panic, ACK) and serialization | n/a |

Pin assignments in these headers are placeholders until the ESP32-S3 wiring is
final.

## Software stack

Nodes are planned to run **Meshtastic** firmware, which handles the mesh, GPS
reporting, telemetry and BLE pairing. The one custom software piece is a
**CoT bridge** that reads Meshtastic packets from meshtasticd (which drives
the MeshStick) and converts them into Cursor-on-Target events for a local
**FreeTAKServer**. Details, setup order and references are in
[docs/software_stack.md](docs/software_stack.md).

## Branches

- `main` — integrated project state
- `nicgab` — hardware/schematic work
- `meshtastic-time` — Meshtastic-based firmware work
- `software` - Server backend work
