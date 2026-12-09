# Wildfire-Mesh-GPS-Node

A wearable LoRa mesh node that tracks wildland firefighters' GPS position and
temperature, relays it hop-by-hop across the mesh, and delivers it to a base
node on the vehicle that puts everyone on a TAK map. Everything runs on local
hardware, so crews keep situational awareness with no cell or internet
coverage.

![Wearable node in its enclosure with the lid open, showing the PCB, battery holder, buzzer and LoRa antenna](pictures/Radio.jpeg)

- **Wearable node**: custom PCB running our fork of Meshtastic.
- **Base node**: an off-the-shelf MeshStick driven by `meshtasticd`, which
  publishes the mesh over MQTT to OpenTAKServer. No custom base hardware.
- **Fallback**: any phone can pair over BLE to a worn node and see the mesh in
  the Meshtastic app, even if the base is down.

Full architecture and failure-mode analysis:
[docs/software_stack.md](docs/software_stack.md).

## Repository layout

```
firmware/             Meshtastic fork (submodule, branch wildfire/2.7)
radio_test_firmware/  Standalone SX1262 SPI test sketch for board bring-up
node_config/          Node config YAMLs and flash/configure scripts
base_station/         meshtasticd + OpenTAKServer + station dashboard
hardware/             KiCad projects (current: wearable-node-boost-ldo-v2/)
pictures/             Board, enclosure and build photos
docs/                 Setup guides, pin map, power budget, proposals, datasheets
```

## Hardware

The current board is
[hardware/wearable-node-boost-ldo-v2/](hardware/wearable-node-boost-ldo-v2/).
Older folders are earlier power-supply variants, kept for reference. Custom
parts live in [hardware/libraries/](hardware/libraries/).

| Function | Part |
|---|---|
| MCU | ESP32-S3-WROOM-1-N4 (4 MB flash, no PSRAM), native USB |
| LoRa | Seeed Wio-SX1262, 915 MHz |
| GPS | u-blox MAX-M10S, ML414H backup cell |
| Temperature | SHT45 on the I2C header (0x44) |
| Power | 1-cell LiFePO4, BQ25171-Q1 charger (USB-C), TPS61023 boost → TPS74601 LDO (3.3 V) |
| Indicators | Power/status/charge LEDs, buzzer, panic button |

| Front | Back |
|---|---|
| ![Assembled v2 board, front](pictures/PCB_Front.jpeg) | ![Assembled v2 board, back](pictures/PCB_back.jpeg) |

| Bring-up on the bench | Fitting the board into an enclosure |
|---|---|
| <img src="pictures/PXL_20261123_070029633.jpg" width="300" alt="v2 board on a cutting mat with GPS module, LoRa module, an external LED and jumper wires attached"> | <img src="pictures/PXL_20261123_070045719.jpg" width="400" alt="Wiring the board into a 3D-printed enclosure"> |

## Firmware

[firmware/](firmware/) is our Meshtastic fork (based on v2.7.26); changes are
listed in [WILDFIRE_CHANGES.md](firmware/WILDFIRE_CHANGES.md). The
`wildfire-wearable` target maps the v2 board's pins
([docs/esp32_pin_map.md](docs/esp32_pin_map.md)).

```
git submodule update --init firmware
```

For bring-up, [radio_test_firmware/](radio_test_firmware/) checks the SX1262
over SPI and prints results on UART0 (J8):
`cd radio_test_firmware && pio run -t upload -t monitor`.

XIAO ESP32S3 dev kits run stock Meshtastic; see
[docs/devboard_bootstrap.md](docs/devboard_bootstrap.md).

## Flashing and configuring nodes

Each radio is configured from a YAML in [node_config/](node_config/). Secrets
like the channel URL live in `node_config/secrets.yaml` (Not really secret) Wearable settings are compiled into the firmware, so a freshly flashed
node boots ready to go:

```
node_config/flash_wearable.sh "Node 3"       # short name becomes N3; erases the board
```

Reconfigure or inspect a radio without reflashing:

```
node_config/configure_node.py node_config/main_node_config.yaml /dev/ttyACM0 "Node 3"
node_config/configure_node.py node_config/meshstick_config.yaml localhost
node_config/compare_node.py   node_config/main_node_config.yaml /dev/ttyACM0
```

More options, including UART flashing:
[docs/flashing_nodes.md](docs/flashing_nodes.md). Built `.bin` files contain
the channel key; don't share them outside the team.

## Base station

Run `base_station/up.sh` on a laptop (macOS, Linux, or WSL2) with the MeshStick
plugged in. See [base_station/README.md](base_station/README.md).

## License

GPLv3 ([LICENSE](LICENSE)). The firmware is a modified fork of
[Meshtastic](https://github.com/meshtastic/firmware), also GPLv3; see
[NOTICE.md](NOTICE.md) for attribution and trademark. If you distribute nodes
or binaries, point recipients to https://github.com/mrmcmah/firmware and tag
the exact commit you built from (e.g. `wildfire-v1.0`).
