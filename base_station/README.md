## Battery Lab Testing

1. Activate virtual environment
2. ''' brew services start meshtasticd'''
3. ''' python -m station.sample_packets'''

## Base Station GPS (u-blox M10S)

The M10S on the UART-to-USB adapter shows up as `/dev/ttyUSB0` (NMEA, 9600 baud).

`./up.sh` starts it automatically (set `GPS_PORT=...` if it picks the wrong port). To run it by hand, from `base_station/`:

```
../.venv/bin/python -m station_gps            # options: --port, --baud, --db, --name, --interval
```
