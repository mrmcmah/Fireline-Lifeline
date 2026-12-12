# Base Station

Runs on a laptop in the vehicle. A MeshStick (USB LoRa radio) is driven by
`meshtasticd`, which feeds:

- **OpenTAKServer** (optional, Docker): every node on the TAK map for ATAK / Webmap.
- **Station dashboard** (this folder, Flask): local map of every firefighter,
  SOS / heat / lost alarms with sound, and a one-click **RETREAT** that sounds
  every wearable's buzzer.

No internet needed except for map tiles.

## Quick start

```
./up.sh               # OpenTAKServer + meshtasticd + dashboard
./up.sh --no-docker   # meshtasticd + dashboard only
```

Dashboard: http://127.0.0.1:8000. OpenTAKServer: http://127.0.0.1:8080.
Ctrl+C stops everything. Click **Arm alarm sound** once so the browser can beep.

![OpenTAKServer Webmap showing the wearable nodes](../docs/screenshots/OpenTAK.jpeg)

`up.sh` checks for Docker, `deployment/.env` and the MeshStick, starts
OpenTAKServer (its RabbitMQ is the MQTT broker on :1883), then meshtasticd
(:4403), then the dashboard. The first run creates `../.venv` and installs
`requirements.txt`.

## Setup (once)

- **meshtasticd**: `brew install meshtastic/tap/meshtasticd` on macOS, or the
  `meshtasticd` package on Linux / WSL2.
- **MeshStick config**: `node_config/configure_node.py node_config/meshstick_config.yaml localhost`
- **OpenTAKServer** (Docker only): copy `deployment/.env.example` to
  `deployment/.env` and set `RABBITMQ_DEFAULT_PASS`.
- **Windows**: attach the MeshStick to WSL2 with
  [usbipd-win](https://github.com/dorssel/usbipd-win)
  (`usbipd attach --wsl --busid <BUSID>` each time it's plugged in).
- **Base GPS** (optional): any USB NMEA GPS. Set `GPS_PORT=/dev/ttyUSB0 ./up.sh`
  if it isn't on the default port.

## Dashboard

![Station dashboard: map, node table, lost-node alarm and RETREAT button](../docs/screenshots/Dashboard.jpeg)

| Feature | Behaviour |
|---|---|
| Node status | `live` < 10 min, `stale` after 10 min, `lost` after 15 min |
| Alarms | SOS (panic button), heat (≥ 70 °C, clears < 55 °C), lost |
| Acknowledge / Resolve | Ack marks an alarm seen; Resolve closes an acked SOS |
| Remove node | ✕ hides a node until it's heard again (not while SOS is open) |
| RETREAT | Bell-character channel message, max one per 10 s, no delivery receipt |

The server binds to `127.0.0.1` only; phones use OpenTAKServer / ATAK.

## Code layout

```
up.sh                 Start everything
deployment/           OpenTAKServer docker-compose and .env.example
station/
  __main__.py         Entry point: radio, lost-node checker, GPS, web server
  radio.py            meshtasticd connection (localhost:4403)
  parse.py            Meshtastic packet -> event
  store.py            SQLite (station.db): packets, nodes, alarms
  status.py           live/stale/lost thresholds and alarm rules
  gps.py              Base station NMEA GPS
  app.py              Flask routes
  static/             Dashboard page, Leaflet bundled locally
  tests/              pytest + recorded sample packets
```

## Testing without a radio

```
python -m pytest station/tests
python -m station.replay              # replays tests/samples.jsonl
python -m station.sample_packets      # record new samples from a live mesh
```

## Troubleshooting

- **MeshStick not found**: plug it in (Windows: `usbipd attach` again).
- **meshtasticd didn't come up on 4403**: check `brew services list` /
  `systemctl status meshtasticd`, and that nothing else holds the radio.
- **No beep**: click **Arm alarm sound**.
- **No node names yet**: they arrive in NODEINFO packets, which can take a while.


## Base Station GPS (u-blox M10S)

The M10S on the UART-to-USB adapter shows up as `/dev/ttyUSB0` (NMEA, 9600 baud).

`./up.sh` starts it automatically (set `GPS_PORT=...` if it picks the wrong port). To run it by hand, from `base_station/`:

```
../.venv/bin/python -m station_gps            # options: --port, --baud, --db, --name, --interval
```
