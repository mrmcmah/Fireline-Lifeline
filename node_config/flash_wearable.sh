#!/usr/bin/env bash
# Build our Meshtastic firmware (target wildfire-wearable, from the firmware
# submodule) with main_node_config.yaml and this node's name built in, flash it
# onto the wearable plugged in over USB, then check its settings.
#
#   node_config/flash_wearable.sh "<long name>" [short name]
#   node_config/flash_wearable.sh "Node 3"          (short name -> N3)
#   node_config/flash_wearable.sh "Mason" MM        (short name: 4 characters max)
#
# Erases the flash first, so the board's old settings and keys are gone and it
# boots with the built-in ones and fresh keys. Exactly one ESP32 board must be plugged in. Needs PlatformIO
# (~/.platformio/penv/bin/pio, or set PIO=).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
FW="$REPO/firmware"
VENV="$REPO/.venv"
# PlatformIO: $PIO, else its own installer's location, else the repo venv or PATH.
if [[ -z ${PIO:-} ]]; then
    for p in "$HOME/.platformio/penv/bin/pio" "$VENV/bin/pio" "$(command -v pio || true)"; do
        [[ -n $p && -x $p ]] && { PIO=$p; break; }
    done
fi
PIO="${PIO:-$HOME/.platformio/penv/bin/pio}"
ENV=wildfire-wearable
CONFIG="$SCRIPT_DIR/main_node_config.yaml"

step() { printf '\n==> %s\n' "$*"; }
die() { echo "error: $*" >&2; exit 1; }

[[ $# -ge 1 && $# -le 2 && -n $1 ]] || { sed -n '2,12p' "$0"; exit 1; }
NAME=$1
SHORT=${2:-}
[[ ${#SHORT} -le 4 ]] || die "short name must be 4 characters or fewer: $SHORT"
NAMES=("$NAME")
[[ -n $SHORT ]] && NAMES+=("$SHORT")
[[ -x $PIO ]] || die "PlatformIO not found at $PIO (pip install platformio, or set PIO=)"
if [[ ! -x $VENV/bin/esptool && ! -x $VENV/bin/esptool.py ]]; then
    step "Setting up venv at $VENV"
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install --quiet --upgrade pip esptool meshtastic
fi
# esptool 5 installs `esptool`; 4.x (the newest for Python 3.9, e.g. macOS's
# python3) installs `esptool.py`. Both take the hyphenated commands used below.
ESPTOOL="$VENV/bin/esptool"
[[ -x $ESPTOOL ]] || ESPTOOL="$VENV/bin/esptool.py"

# The board's USB serial device. Linux: its stable by-id name (ttyACM numbers
# can change when it reboots). macOS: /dev/cu.usbmodem*.
find_port() {
    if [[ $(uname) == Darwin ]]; then
        compgen -G "/dev/cu.usbmodem*" || true
    else
        compgen -G "/dev/serial/by-id/usb-Espressif*" || true
    fi
}
# No mapfile: macOS ships bash 3.2. Port names have no spaces.
read_ports() { PORTS=(); local p; while read -r p; do [[ -n $p ]] && PORTS+=("$p"); done < <(find_port); }
read_ports
[[ ${#PORTS[@]} -eq 1 ]] || die "expected one ESP32 board on USB, found ${#PORTS[@]}: ${PORTS[*]:-none}"
PORT=${PORTS[0]}
echo "Board: $PORT"

step "Building $ENV"
(cd "$FW" && WILDFIRE_NODE_NAME="$NAME" WILDFIRE_NODE_SHORT_NAME="$SHORT" "$PIO" run -e "$ENV")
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
    read_ports
    [[ ${#PORTS[@]} -eq 1 ]] && break
    sleep 0.5
done
[[ ${#PORTS[@]} -eq 1 ]] || die "the board didn't come back on USB after flashing"
PORT=${PORTS[0]}
sleep 10   # first boot formats the filesystem and generates keys

step "Checking its settings"
"$VENV/bin/python" "$SCRIPT_DIR/compare_node.py" "$CONFIG" "$PORT" "${NAMES[@]}"
