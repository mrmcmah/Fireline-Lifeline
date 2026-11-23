# Wildfire-Mesh-GPS-Node

A wearable LoRa mesh node that tracks wildland firefighters' GPS position and
temperature, relays that telemetry hop-by-hop across a mesh of other nodes, and
delivers it to a MeshStick base node on the vehicle that puts everyone on a TAK map
(OpenTAKServer / Webmap / ATAK). The whole pipeline runs on local hardware, so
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
meshtasticd ── MQTT ──▶  OpenTAKServer (local)  →  Webmap / ATAK / remote WFTAK relay
```

- **Wearable node**: a custom PCB with an ESP32-S3-WROOM-1, a Seeed
  Wio-SX1262 LoRa module, a u-blox MAX-M10S GPS and an SHT45 temperature
  sensor. It runs on a single LiFePO4 cell and charges over USB-C. It runs our
  fork of Meshtastic.
- **Base node**: a MeshStick, an off-the-shelf USB LoRa radio plugged into the
  bridge machine and driven by `meshtasticd` (Meshtastic running on Linux).
  meshtasticd publishes the mesh over MQTT to OpenTAKServer, which turns it
  into CoT for ATAK.
  No custom base-station hardware is needed.
- **Fallback**: any phone can pair over BLE to the node someone is wearing and
  use the Meshtastic app to see the mesh, even if the gateway is down.

See [docs/software_stack.md](docs/software_stack.md) for the full
architecture, setup steps and failure-mode analysis.

## Repository layout

```
firmware/                 Meshtastic fork (git submodule, branch wildfire/2.7)
  variants/esp32s3/wildfire_wearable/   Our board variant (pins, build flags)
node_config/              Flash and configure radios
  flash_wearable.sh       Build, flash and configure one wearable
  configure_node.py       Apply a config YAML to a radio, then verify it
  compare_node.py         Read-only diff of a radio's config against a YAML
  main_node_config.yaml   Config for the custom wearable boards
  dev_node_config.yaml    Config for the XIAO ESP32S3 dev boards
  base_config.yaml        Config for the MeshStick base node
  devboard_bootstrap.sh   Set up the venv and stock firmware for a dev board
hardware/
  wearable-node-boost-ldo-v2/   Current wearable PCB (KiCad)
  wearable-node-boost-ldo/      Earlier revisions, kept for reference
  wearable-node-buckboost/
  wearable-node-v1/
  libraries/              Shared KiCad symbols, footprints and 3D models
docs/
  software_stack.md       Software architecture, TAK integration, resilience plan
  fts_system_plan.md      How to stand up and run FreeTAKServer on the base station
  base_station_setup.md   MeshStick + meshtasticd setup
  devboard_bootstrap.md   XIAO ESP32S3 + Wio-SX1262 dev board setup
  esp32_pin_map.md        Every ESP32-S3 pad on the v2 board and its firmware setting
  Power_budget/           Power budgets and duty-cycle timeline
  Proposals/              Project proposal, spec, BOMs and feedback
  datasheets/             Datasheets for the main parts
  *.docx                  Stakeholder meeting notes (DNR, BCWS, French firefighters)
```

## Hardware

The current board is
[hardware/wearable-node-boost-ldo-v2/](hardware/wearable-node-boost-ldo-v2/),
a hierarchical KiCad project (Processor, LoRa, GPS, Sensors, PowerSupply, USB,
Indicators, TestPoints). Main parts:

| Function | Part |
|---|---|
| MCU | ESP32-S3-WROOM-1-N4 (4 MB flash, no PSRAM), native USB |
| LoRa | Seeed Wio-SX1262, 915 MHz |
| GPS | u-blox MAX-M10S, ML414H backup cell |
| Temperature | SHT45 breakout on the I2C header (0x44) |
| Charger | TI BQ25171-Q1, 1-cell LiFePO4 (3.60 V), ~0.5 A from USB-C, NTC on the cell |
| Power | TPS61023 boost to 3.72 V, then TPS74601 LDO to 3.3 V; TPS3840 supervisors |
| Indicators | Power LED, status LED, charge LED, buzzer, panic button |

Jumpers JP1 and JP2 let you swap the onboard charger or boost for plug-in
modules during bring-up. Design notes and calculations are on the schematic
sheets. The older folders are earlier power-supply variants and aren't being
updated.

Parts that aren't in KiCad's built-in libraries live in
[hardware/libraries/](hardware/libraries/). The projects use relative library
paths, so they open correctly after a fresh clone.

## Firmware

[firmware/](firmware/) is a submodule pointing at our Meshtastic fork
(`wildfire/2.7`, based on v2.7.26). The only change from upstream so far is
the `wildfire-wearable` PlatformIO target in
[variants/esp32s3/wildfire_wearable/](firmware/variants/esp32s3/wildfire_wearable/),
which maps Meshtastic's pin settings to the v2 board.
[docs/esp32_pin_map.md](docs/esp32_pin_map.md) lists every pin.

```
git submodule update --init firmware
```

The XIAO ESP32S3 + Wio-SX1262 dev kits run stock Meshtastic (`seeed-xiao-s3`)
and don't need this fork. See
[docs/devboard_bootstrap.md](docs/devboard_bootstrap.md).

## Flashing and configuring nodes

Every radio is configured from a YAML file in [node_config/](node_config/). The team channel
URL and other secrets are referenced as `!secret <name>` and live in
`node_config/secrets.yaml`, which is tracked in git, so anyone with the repo can
join and read the mesh.

Flash and configure a wearable (needs PlatformIO; erases the board first):

```
node_config/flash_wearable.sh "Node 3"          # short name becomes N3
```

Reconfigure a radio without reflashing, or check what's on it:

```
node_config/configure_node.py node_config/main_node_config.yaml /dev/ttyACM0 "Node 3"
node_config/configure_node.py node_config/base_config.yaml localhost      # MeshStick via meshtasticd
node_config/compare_node.py   node_config/main_node_config.yaml /dev/ttyACM0
```

`configure_node.py` sends only the settings that differ, one `--set` at a
time, because batched settings transactions don't save on firmware 2.7. It
then reboots the radio and reads the config back to verify it.

## Base station

The base node is a MeshStick run by `meshtasticd` on a laptop (macOS, Linux, or Windows via WSL2), alongside
OpenTAKServer and the station dashboard (map, SOS alarms, retreat). See
[base_station/README.md](base_station/README.md) for setup and daily use
(`base_station/up.sh` starts everything).

## Branches

- `main`: integrated project state
- `hardware`: PCB and schematic work
- `meshtastic-time`: firmware fork, node tooling and base station work
- `software` - Server backend work
