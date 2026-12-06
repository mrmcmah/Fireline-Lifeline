#!/usr/bin/env bash
# Start the base station: OpenTAKServer, meshtasticd, then the station dashboard.
# Usage: ./up.sh [--no-docker]   (Ctrl+C stops everything)
#   --no-docker: skip OpenTAKServer, run only meshtasticd + dashboard (automatic if Docker isn't installed)
set -euo pipefail
cd "$(dirname "$0")"          # run from base_station/ no matter where you call it

COMPOSE="deployment/docker-compose.yml"
PY="../.venv/bin/python"
USE_DOCKER=1
[ "${1:-}" = --no-docker ] && USE_DOCKER=0

say()  { echo "[up] $1"; }
fail() { echo "[up] ERROR: $1" >&2; exit 1; }

# First run only: create the venv and install packages
if [ ! -x "$PY" ]; then
    say "First run: creating the venv and installing packages"
    python3 -m venv ../.venv
    "$PY" -m pip install -r requirements.txt
fi

# macOS uses Homebrew's meshtasticd; Linux and Windows (inside WSL2) use apt + systemd
if [ "$(uname)" = Darwin ]; then
    has_stick() { system_profiler SPUSBHostDataType | grep -qi 1a86; }
    meshd()     { brew services "$1" meshtasticd; }
else
    has_stick() { lsusb | grep -qi 1a86:5512; }
    meshd()     { sudo systemctl "$1" meshtasticd; }
fi

# Check tools and hardware before starting anything
if [ "$USE_DOCKER" = 1 ] && ! command -v docker >/dev/null; then
    say "Docker isn't installed: skipping OpenTAKServer"
    USE_DOCKER=0
fi
if [ "$USE_DOCKER" = 1 ]; then
    docker info >/dev/null 2>&1 || fail "Docker Desktop isn't running. Open it, or run ./up.sh --no-docker"
    [ -f deployment/.env ] || fail "Missing deployment/.env (needs RABBITMQ_DEFAULT_PASS)"
fi
has_stick || fail "MeshStick not found. Plug it in (Windows: usbipd attach --wsl, see README)"
say "Checks OK"

wait_for() {                       # usage: wait_for NAME PORT SECONDS
    say "Waiting for $1 on port $2..."
    for _ in $(seq 1 "$3"); do
        if nc -z localhost "$2"; then
            say "$1 is up"
            return 0
        fi
        sleep 1
    done
    fail "$1 didn't come up on port $2 within $3 s"
}
cleanup() {
    say "Stopping..."
    meshd stop || true
    if [ "$USE_DOCKER" = 1 ]; then
        docker compose -f "$COMPOSE" down || true 
    fi
}
trap cleanup EXIT

# OpenTAKServer first: its RabbitMQ is the MQTT broker meshtasticd publishes to
if [ "$USE_DOCKER" = 1 ]; then
    say "Starting OpenTAKServer..."
    docker compose -f "$COMPOSE" up -d
    wait_for "RabbitMQ (MQTT)" 1883 60
    wait_for "OpenTAKServer web UI" 8080 180
fi

say "Starting meshtasticd..."
meshd start
wait_for "meshtasticd" 4403 30



say "Dashboard: http://127.0.0.1:8000"
[ "$USE_DOCKER" = 1 ] && say "OpenTAKServer: http://127.0.0.1:8080"
"$PY" -m station                                 # no exec, so cleanup still runs