#!/usr/bin/env bash
# Build our Meshtastic firmware (target wildfire-wearable, from the firmware
# submodule) with main_node_config.yaml and this node's name built in, flash it
# onto the wearable plugged in over USB, then check its settings.
#
#   node_config/flash_wearable.sh "<name>"
#   node_config/flash_wearable.sh "Node 3"          (short name -> N3)
#
# Erases the flash first, so the board's old settings and keys are gone and it
# boots with the built-in ones and fresh keys. Exactly one ESP32 board must be plugged in. Needs PlatformIO
# (~/.platformio/penv/bin/pio, or set PIO=).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
FW="$REPO/firmware"
VENV="$REPO/.venv"
PIO="${PIO:-$HOME/.platformio/penv/bin/pio}"
ENV=wildfire-wearable
CONFIG="$SCRIPT_DIR/main_node_config.yaml"

step() { printf '\n==> %s\n' "$*"; }
die() { echo "error: $*" >&2; exit 1; }

[[ $# -eq 1 && -n $1 ]] || { sed -n '2,11p' "$0"; exit 1; }
NAME=$1
[[ -x $PIO ]] || die "PlatformIO not found at $PIO (pip install platformio, or set PIO=)"
if [[ ! -x $VENV/bin/esptool ]]; then
    step "Setting up venv at $VENV"
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install --quiet --upgrade pip esptool meshtastic
fi
ESPTOOL="$VENV/bin/esptool"

# The board's USB serial device, by its stable by-id name (ttyACM numbers can
# change when it reboots).
find_port() { compgen -G "/dev/serial/by-id/usb-Espressif*" || true; }
mapfile -t PORTS < <(find_port)
[[ ${#PORTS[@]} -eq 1 ]] || die "expected one ESP32 board on USB, found ${#PORTS[@]}: ${PORTS[*]:-none}"
PORT=${PORTS[0]}
echo "Board: $PORT"

step "Building $ENV"
(cd "$FW" && WILDFIRE_NODE_NAME="$NAME" "$PIO" run -e "$ENV")
FACTORY="$(ls "$FW/.pio/build/$ENV"/firmware-*.factory.bin)"

step "Flashing $(basename "$FACTORY")"
"$ESPTOOL" --port "$PORT" erase-flash
# No filesystem image: the firmware formats its partition on first boot.
"$ESPTOOL" --port "$PORT" --after no-reset write-flash 0x0 "$FACTORY"
# esptool's default RTS reset can leave the ESP32-S3 in the bootloader; a
# watchdog reset boots it properly.
"$ESPTOOL" --port "$PORT" --before no-reset --after watchdog-reset chip-id

step "Waiting for Meshtastic to boot"
for _ in $(seq 60); do
    mapfile -t PORTS < <(find_port)
    [[ ${#PORTS[@]} -eq 1 ]] && break
    sleep 0.5
done
[[ ${#PORTS[@]} -eq 1 ]] || die "the board didn't come back on USB after flashing"
PORT=${PORTS[0]}
sleep 10   # first boot formats the filesystem and generates keys

step "Checking its settings"
"$VENV/bin/python" "$SCRIPT_DIR/compare_node.py" "$CONFIG" "$PORT" "$NAME"
