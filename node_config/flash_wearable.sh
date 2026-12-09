#!/usr/bin/env bash
# Build the wildfire-wearable firmware with main_node_config.yaml and this
# node's name baked in, flash the wearable on USB, then check its settings.
#     flash_wearable.sh "<node name>" [<short name>]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
FW="$REPO/firmware"
VENV="$REPO/.venv"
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

[[ $# -ge 1 && $# -le 2 && -n $1 ]] || die 'usage: flash_wearable.sh "<node name>" [<short name>]'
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
# esptool 4.x (the newest for macOS's Python 3.9) installs esptool.py.
ESPTOOL="$VENV/bin/esptool"
[[ -x $ESPTOOL ]] || ESPTOOL="$VENV/bin/esptool.py"

# by-id on Linux: ttyACM numbers can change when the board reboots.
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
"$ESPTOOL" --port "$PORT" --after no-reset write-flash 0x0 "$FACTORY"
# The default RTS reset can leave the S3 in the bootloader.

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
