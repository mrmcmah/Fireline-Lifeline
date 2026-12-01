#!/usr/bin/env bash
# Start the base station: OpenTAKServer, meshtasticd, then the station dashboard.
# Usage: ./up.sh   (Ctrl+C stops everything)
set -euo pipefail
cd "$(dirname "$0")"          # run from base_station/ no matter where you call it

COMPOSE="deployment/docker-compose.yml"
PY="../.venv/bin/python"

say()  { echo "[up] $1"; }
fail() { echo "[up] ERROR: $1" >&2; exit 1; }

# First run only: create the venv and install packages (needs internet)
if [ ! -x "$PY" ]; then
    say "First run: creating the venv and installing packages (needs internet)..."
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
command -v docker >/dev/null || fail "Docker isn't installed"
docker info >/dev/null 2>&1  || fail "Docker Desktop isn't running. Open it and try again"
[ -f deployment/.env ]       || fail "Missing deployment/.env (needs RABBITMQ_DEFAULT_PASS)"
has_stick || fail "MeshStick not found. Plug it in (Windows: usbipd attach --wsl, see README)"
say "Docker and MeshStick OK"

# Base GPS (u-blox M10S on an FTDI adapter) is optional: warn if it's missing
GPS_PORT="${GPS_PORT:-$(ls /dev/serial/by-id/*FTDI* /dev/cu.usbserial-* /dev/ttyUSB0 2>/dev/null | head -n 1 || true)}"
[ -n "$GPS_PORT" ] || say "WARNING: base GPS not found, Base won't have a position (set GPS_PORT=... to override)"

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

# OpenTAKServer first: its RabbitMQ is the MQTT broker meshtasticd publishes to
say "Starting OpenTAKServer..."
docker compose -f "$COMPOSE" up -d
wait_for "RabbitMQ (MQTT)" 1883 60
wait_for "OpenTAKServer web UI" 8080 180

say "Starting meshtasticd..."
meshd start
wait_for "meshtasticd" 4403 30

GPS_PID=""
cleanup() {
    say "Stopping..."
    [ -n "$GPS_PID" ] && kill "$GPS_PID" 2>/dev/null || true
    meshd stop || true
    docker compose -f "$COMPOSE" down || true    # never add -v: it deletes OTS data
}
trap cleanup EXIT

if [ -n "$GPS_PORT" ]; then
    say "Starting base GPS on $GPS_PORT..."
    "$PY" -m station_gps --port "$GPS_PORT" &
    GPS_PID=$!
fi

say "Dashboard: http://127.0.0.1:8000   OpenTAKServer: http://127.0.0.1:8080"
"$PY" -m station                                 # no exec, so cleanup still runs