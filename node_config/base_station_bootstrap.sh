#!/usr/bin/env bash
# Set up a laptop as the base station: meshtasticd driving a MeshStick USB LoRa
# radio, started when the stick is plugged in and stopped when it's removed.
# See docs/base_station_setup.md for what each step does.
#
# Installs meshtasticd, selects the MeshStick radio config, turns on the web
# client, installs a udev rule that ties the service to the stick, and creates
# <repo>/.venv with the Meshtastic CLI, then applies base_config.yaml to the
# stick if it's plugged in. Needs sudo. Safe to re-run.
#
# Attach the antenna before running: applying the config sets the region, after
# which the radio transmits.
#
#     base_station_bootstrap.sh ["<node name>"]     # default: name in base_config.yaml

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV="$REPO/.venv"
CONF=/etc/meshtasticd
RULE=/etc/udev/rules.d/61-meshstick-service.rules

NAME="${1:-}"

step() { printf '\n==> %s\n' "$*"; }
die() { echo "error: $*" >&2; exit 1; }

[[ $EUID -ne 0 ]] || die "run as your normal user, not root (it uses sudo where needed)"
command -v apt >/dev/null || die "this script needs an apt-based distro (Ubuntu/Debian)"

# --- meshtasticd ------------------------------------------------------------

if dpkg -s meshtasticd >/dev/null 2>&1; then
    step "meshtasticd already installed"
else
    step "Installing meshtasticd"
    sudo add-apt-repository -y ppa:meshtastic/beta
    sudo apt update
    sudo apt install -y meshtasticd
fi

# --- MeshStick radio config -------------------------------------------------

step "Selecting the MeshStick radio config"
sudo cp "$CONF/available.d/lora-usb-meshstick-1262.yaml" "$CONF/config.d/"

# --- Web client -------------------------------------------------------------

step "Enabling the web client (https://localhost:9443)"
sudo sed -i -E \
    -e 's|^#?\s*(Webserver:)|\1|' \
    -e 's|^#\s*(  Port: 9443)|\1|' \
    -e 's|^#\s*(  RootPath: )|\1|' \
    "$CONF/config.yaml"
grep -q '^  Port: 9443' "$CONF/config.yaml" \
    || die "couldn't enable the Webserver section in $CONF/config.yaml; edit it by hand"

# --- Start on plug-in, stop on unplug ---------------------------------------
# The package's own udev rule (60-meshtasticd.rules) already gives the service
# access to the stick. This one starts/stops the service with it. The unit has
# Restart=always, so it must not be enabled at boot or it would restart-loop
# whenever the stick is absent. Both events match on the whole USB device, not
# its interfaces, so they fire once.

step "Installing udev rule $RULE"
sudo tee "$RULE" >/dev/null <<'EOF'
# Start meshtasticd when the MeshStick (QinHeng CH341, 1a86:5512) is plugged in
# and stop it when it's removed.
ACTION=="add", SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="1a86", ATTR{idProduct}=="5512", TAG+="systemd", ENV{SYSTEMD_WANTS}="meshtasticd.service"
ACTION=="remove", SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ENV{PRODUCT}=="1a86/5512/*", RUN+="/usr/bin/systemctl --no-block stop meshtasticd.service"
EOF
sudo udevadm control --reload

step "Disabling meshtasticd at boot (udev starts it instead)"
sudo systemctl disable meshtasticd.service 2>/dev/null || true

# --- Kernel driver ----------------------------------------------------------
# Newer kernels ship spi-ch341, which claims the stick, so meshtasticd's own
# libusb driver fails with "Could not open SPI: -2". Keep the kernel one off.

step "Keeping the kernel spi_ch341 driver off the MeshStick"
echo "blacklist spi_ch341" | sudo tee /etc/modprobe.d/meshstick.conf >/dev/null
sudo modprobe -r spi_ch341 2>/dev/null || true

# --- Meshtastic CLI ---------------------------------------------------------

step "Setting up venv at $VENV"
[[ -x "$VENV/bin/python" ]] || python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip meshtastic pyyaml
echo "meshtastic $("$VENV/bin/meshtastic" --version)"

# --- Start and configure ----------------------------------------------------

if ! lsusb | grep -q 1a86:5512; then
    step "Done"
    echo "MeshStick not detected. Attach the antenna and plug it in: meshtasticd"
    echo "will start by itself. Then re-run this script to apply the team config."
    exit 0
fi

step "Starting meshtasticd via the udev rule"
sudo systemctl reset-failed meshtasticd.service 2>/dev/null || true
sudo udevadm trigger --action=add --subsystem-match=usb \
    --attr-match=idVendor=1a86 --attr-match=idProduct=5512
for _ in $(seq 60); do
    systemctl is-active --quiet meshtasticd.service \
        && (exec 3<>/dev/tcp/localhost/4403) 2>/dev/null && break
    sleep 0.5
done
if ! (exec 3<>/dev/tcp/localhost/4403) 2>/dev/null; then
    journalctl -u meshtasticd -n 15 --no-pager || true
    die "meshtasticd isn't answering on port 4403; see the log above"
fi

step "Applying base_config.yaml"
"$VENV/bin/python" "$SCRIPT_DIR/configure_node.py" "$SCRIPT_DIR/base_config.yaml" localhost ${NAME:+"$NAME"}

step "Done"
echo "Web client: https://localhost:9443 (accept the self-signed certificate)."
echo "Unplug and re-plug the stick any time: meshtasticd follows it."
