# Commands

## Setup

```bash
git submodule update --init firmware
pip install platformio
.venv/bin/pip install -r base_station/requirements.txt
node_config/base_station_bootstrap.sh "Base"
node_config/devboard_bootstrap.sh
```

## Base station

```bash
cd base_station && ./up.sh
```

```bash
cd base_station
../.venv/bin/python -m station
../.venv/bin/python -m station_gps
../.venv/bin/python -m station_gps --port /dev/ttyUSB0 --baud 9600 --name Base --interval 5
../.venv/bin/python -m station.sample_packets
../.venv/bin/python -m station.replay
../.venv/bin/python -m pytest station/tests
docker compose -f deployment/docker-compose.yml up -d
docker compose -f deployment/docker-compose.yml down
```

```bash
sudo systemctl start meshtasticd
sudo systemctl stop meshtasticd
sudo systemctl status meshtasticd
journalctl -u meshtasticd -f
```

## Flash wearable (USB) (CHANGE THE NAME)

```bash
node_config/flash_wearable.sh "Node 1"
node_config/flash_wearable.sh "Node 1" N1        # optional short name, 4 chars max
```

## Flash wearable (UART) (CHANGE THE NAME)

```bash
cd firmware
WILDFIRE_NODE_NAME="Node 1" ~/.platformio/penv/bin/pio run -e wildfire-wearable
../.venv/bin/esptool --port /dev/ttyUSB0 --before no-reset erase-flash
../.venv/bin/esptool --port /dev/ttyUSB0 --before no-reset write-flash 0x0 .pio/build/wildfire-wearable/firmware-*.factory.bin
```

## Node config

```bash
node_config/configure_node.py node_config/main_node_config.yaml /dev/ttyACM0 "Node 1"
node_config/configure_node.py node_config/base_config.yaml localhost "Base"
node_config/compare_node.py node_config/main_node_config.yaml /dev/ttyACM0 "Node 1"
node_config/compare_node.py node_config/base_config.yaml localhost
node_config/serial_log.py /dev/ttyACM0 boot.log
```

## Meshtastic CLI

```bash
.venv/bin/meshtastic --host localhost --info
.venv/bin/meshtastic --host localhost --nodes
.venv/bin/meshtastic --host localhost --set-owner Base --set-owner-short BASE
.venv/bin/meshtastic --host localhost --qr
.venv/bin/meshtastic --host localhost --sendtext "hello"
.venv/bin/meshtastic --port /dev/ttyACM0 --info
```

## Temp logger

```bash
cd temp_logger
~/.platformio/penv/bin/pio run
~/.platformio/penv/bin/pio run -t upload --upload-port /dev/ttyACM0
~/.platformio/penv/bin/pio device monitor -p /dev/ttyACM0
../.venv/bin/python download_log.py /dev/ttyACM0 temps.csv
```

## Temp logger (UART)

```bash
cd temp_logger
~/.platformio/penv/bin/pio run -e wearable-temp-logger-uart -t upload --upload-port /dev/ttyUSB0
~/.platformio/penv/bin/pio device monitor -p /dev/ttyUSB0
../.venv/bin/python download_log.py /dev/ttyUSB0 temps.csv
```
