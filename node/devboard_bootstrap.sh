#!/usr/bin/env bash
# Set up everything needed to flash a Seeed XIAO ESP32S3 + Wio-SX1262 dev
# board with Meshtastic. See devboard_bootstrap.md for the full walkthrough.
#
# Creates <repo>/.venv with esptool and the Meshtastic CLI, then downloads the
# latest seeed-xiao-s3 firmware into .firmware/<version>/ next to this script and verifies
# its checksums. Doesn't touch the board; it prints the flash commands at the end.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV="$REPO/.venv"
FW_DIR="$SCRIPT_DIR/.firmware"
TARGET=seeed-xiao-s3

step() { printf '\n==> %s\n' "$*"; }
die() { echo "error: $*" >&2; exit 1; }

# --- Tooling ----------------------------------------------------------------

if dpkg -s esptool >/dev/null 2>&1; then
    echo "warning: the distro esptool package is installed. It's missing the"
    echo "         ESP32-S3 stub flasher and breaks outside the venv. Remove it with:"
    echo "             sudo apt remove esptool"
fi

step "Setting up venv at $VENV"
[[ -x "$VENV/bin/python" ]] || python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip esptool meshtastic
PY="$VENV/bin/python"
echo "esptool $("$VENV/bin/esptool" version | tail -1), meshtastic $("$VENV/bin/meshtastic" --version)"

# --- Firmware ---------------------------------------------------------------

step "Resolving latest Meshtastic release"
TAG="$(curl -fsSL https://api.github.com/repos/meshtastic/firmware/releases/latest \
    | "$PY" -I -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])')" \
    || die "couldn't look up the latest release"
VER="${TAG#v}"
echo "Release: $TAG"

DEST="$FW_DIR/$VER"
ZIP="$DEST/firmware-esp32s3-$VER.zip"
mkdir -p "$DEST"
if [[ ! -f "$ZIP" ]]; then
    step "Downloading firmware-esp32s3-$VER.zip"
    curl -fL --progress-bar -o "$ZIP.part" \
        "https://github.com/meshtastic/firmware/releases/download/$TAG/firmware-esp32s3-$VER.zip"
    mv "$ZIP.part" "$ZIP"
fi
"$PY" -I - "$ZIP" "$DEST" "$TARGET-$VER" <<'EOF'
import sys, zipfile
zip_path, dest, stem = sys.argv[1:]
with zipfile.ZipFile(zip_path) as z:
    z.extractall(dest, [n for n in z.namelist() if stem in n and "/" not in n])
EOF

FACTORY="$DEST/firmware-$TARGET-$VER.factory.bin"
LITTLEFS="$DEST/littlefs-$TARGET-$VER.bin"
MTJSON="$DEST/firmware-$TARGET-$VER.mt.json"
for f in "$FACTORY" "$LITTLEFS" "$MTJSON"; do
    [[ -f "$f" ]] || die "missing $(basename "$f") in the release zip"
done

step "Verifying checksums against $(basename "$MTJSON")"
# Prints the spiffs (filesystem) partition offset on success.
FS_OFFSET="$("$PY" -I - "$MTJSON" "$DEST" <<'EOF'
import hashlib, json, os, sys
meta = json.load(open(sys.argv[1]))
dest = sys.argv[2]
for f in meta["files"]:
    if f["name"].endswith(".factory.bin") or f.get("part_name") == "spiffs":
        path = os.path.join(dest, f["name"])
        if hashlib.md5(open(path, "rb").read()).hexdigest() != f["md5"]:
            sys.exit(f"checksum mismatch: {f['name']}")
        print(f"  ok  {f['name']}", file=sys.stderr)
print(next(p["offset"] for p in meta["part"] if p["name"] == "spiffs"))
EOF
)"

# --- Next steps -------------------------------------------------------------

step "Done"
cat <<EOF
Firmware files: $DEST

Flash the board with Meshtastic firmware if necessary:
  source "$VENV/bin/activate"
  esptool --port /dev/ttyACM0 erase-flash
  esptool --port /dev/ttyACM0 --after no-reset write-flash \\
      0x0 "$FACTORY" \\
      $FS_OFFSET "$LITTLEFS"
  esptool --port /dev/ttyACM0 --before no-reset --after watchdog-reset chip-id

Then, with the antenna attached:
  meshtastic --port /dev/ttyACM0 --info
  meshtastic --port /dev/ttyACM0 --set lora.region US
  meshtastic --port /dev/ttyACM0 --set telemetry.environment_measurement_enabled true \\
      --set telemetry.environment_update_interval 300
EOF
