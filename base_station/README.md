## Raw packet instructions

1. Activate virtual environment (first time: run `./up.sh` once to create it)
2. `brew services start meshtasticd`
3. `python -m station.sample_packets`

## Dashboard without Docker

1. One-time: `brew install meshtastic/tap/meshtasticd`
2. Plug in the MeshStick
3. `./up.sh --no-docker`
4. Open http://127.0.0.1:8000
