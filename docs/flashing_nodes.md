# Flashing Nodes

Every setting in [main_node_config.yaml](../node_config/main_node_config.yaml)
and `secrets.yaml` is built into the firmware, along with the node's name. A
freshly flashed node boots fully configured, with nothing to set up afterwards.

## One-time setup

```
git submodule update --init firmware
pip install platformio
```

PlatformIO should end up at `~/.platformio/penv/bin/pio`. If it's somewhere
else, set `PIO=/path/to/pio`. The script creates the repo's `.venv` (esptool
and the Meshtastic CLI) the first time it runs.

## Flash over USB

Plug in **one** wearable over USB with its antenna attached, then:

```
node_config/flash_wearable.sh "Node 1"
```

The name sets the short name too: "Node 1" becomes N1. To pick the short name
yourself (4 characters max), add it after the long name:
`node_config/flash_wearable.sh "Mason" MM`. The script builds the
firmware for that node, erases the board, flashes it, and checks every setting
against the YAML. It ends with "All settings match." if everything worked.

## Flash over UART (J8 header)

Build the firmware for the node, then flash it with esptool through a USB-UART
adapter:

```
cd firmware
WILDFIRE_NODE_NAME="Node 1" ~/.platformio/penv/bin/pio run -e wildfire-wearable
```

Put the board into flash mode: hold **BOOT**, press and release **RESET**,
then release BOOT. Then:

```
../.venv/bin/esptool --port /dev/ttyUSB0 --before no-reset erase-flash
../.venv/bin/esptool --port /dev/ttyUSB0 --before no-reset write-flash 0x0 .pio/build/wildfire-wearable/firmware-*.factory.bin
```

Press **RESET** to boot it. There's no settings check over UART; plug in USB
and run `node_config/compare_node.py node_config/main_node_config.yaml
/dev/ttyACM0 "Node 1"` if you want one.

## Changing settings

Edit `main_node_config.yaml` and reflash. To update a node without
reflashing, plug it in over USB and run:

```
node_config/configure_node.py node_config/main_node_config.yaml /dev/ttyACM0 "Node 1"
```

Don't share the built `.bin` files outside the team: they contain the channel key.
