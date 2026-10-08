#!/usr/bin/env bash
# Apply the shared node config to one radio, with its own name.
#
#   node/configure_node.sh <port> "<long name>" <short name>
#   node/configure_node.sh /dev/ttyACM0 "Node 3" N3
#
# Adds the owner name to node_config.yaml in a temporary file and applies it
# with `meshtastic --configure`, so the radio reboots once.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
CONFIG="$SCRIPT_DIR/node_config.yaml"

die() { echo "error: $*" >&2; exit 1; }

[[ $# -eq 3 ]] || die "usage: $0 <port> \"<long name>\" <short name>"
PORT="$1" LONG="$2" SHORT="$3"
[[ ${#SHORT} -le 4 ]] || die "short name must be 4 characters or fewer"
[[ -e "$PORT" ]] || die "no such port: $PORT"

MESHTASTIC="${MESHTASTIC:-$(command -v meshtastic || echo "$REPO/.venv/bin/meshtastic")}"
[[ -x "$MESHTASTIC" ]] || die "meshtastic CLI not found; activate the venv or run node/devboard_bootstrap.sh"
PY="$(dirname "$MESHTASTIC")/python"

MERGED="$(mktemp --suffix=.yaml)"
trap 'rm -f "$MERGED"' EXIT

"$PY" -I - "$CONFIG" "$LONG" "$SHORT" "$MERGED" <<'EOF'
import sys, yaml
config_path, long_name, short_name, out_path = sys.argv[1:]
config = yaml.safe_load(open(config_path)) or {}
config["owner"] = long_name
config["owner_short"] = short_name
yaml.safe_dump(config, open(out_path, "w"), sort_keys=False)
EOF

echo "Configuring $PORT as \"$LONG\" ($SHORT)"
"$MESHTASTIC" --port "$PORT" --configure "$MERGED"
echo "Done. The radio reboots to apply the config; a serial-disconnect warning here is expected."
