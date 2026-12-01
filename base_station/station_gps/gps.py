"""
gps.py

Read the base station's u-blox M10S (NMEA over a UART-to-USB adapter) and
overwrite the position of the mesh node named "Base" in the database the
dashboard reads. Only lat/lon/last_position_at are touched: last_heard and
status still come from the radio.

Run from base_station/, next to the dashboard's station.db:
    ../.venv/bin/python -m station_gps [--port /dev/ttyUSB0] [--baud 9600]
"""
import argparse, datetime, logging, time
import serial
from station.store import Store

log = logging.getLogger("station_gps")


def checksum_ok(line):
    """True if a '$...*hh' sentence has a correct XOR checksum"""
    if not line.startswith("$") or "*" not in line:
        return False
    body, _, given = line[1:].partition("*")
    calc = 0
    for ch in body:
        calc ^= ord(ch)
    try:
        return calc == int(given[:2], 16)
    except ValueError:
        return False


def to_degrees(value, hemi):
    """NMEA ddmm.mmmm / dddmm.mmmm + N/S/E/W -> signed decimal degrees"""
    if not value or not hemi:
        return None
    dot = value.index(".") if "." in value else len(value)
    deg = float(value[:dot - 2]) + float(value[dot - 2:]) / 60
    return -deg if hemi in "SW" else deg


def parse(line):
    """One NMEA sentence -> dict of fields, or None if unused/invalid"""
    line = line.strip()
    if not checksum_ok(line):
        return None
    f = line[1:line.index("*")].split(",")
    kind = f[0][2:]  # drop talker id (GP, GN, GL, ...)

    if kind == "GGA" and len(f) >= 10:
        quality = int(f[6] or 0)
        out = {"fix": quality > 0, "sats": int(f[7] or 0),
               "hdop": float(f[8]) if f[8] else None}
        if quality > 0:
            out |= {"lat": to_degrees(f[2], f[3]), "lon": to_degrees(f[4], f[5]),
                    "alt": float(f[9]) if f[9] else None}
        return out

    if kind == "RMC" and len(f) >= 10 and f[2] == "A" and f[1] and f[9]:
        t, d = f[1], f[9]  # hhmmss.ss, ddmmyy
        dt = datetime.datetime(2000 + int(d[4:6]), int(d[2:4]), int(d[0:2]),
                               int(t[0:2]), int(t[2:4]), int(float(t[4:])),
                               tzinfo=datetime.timezone.utc)
        return {"sent_at": dt.timestamp()}

    return None


def run(port, baud, store, interval, name):
    state, last_write = {}, 0.0
    with serial.Serial(port, baud, timeout=2) as ser:
        log.info("reading %s @ %d baud", port, baud)
        while True:
            raw = ser.readline()
            if not raw:
                continue
            fields = parse(raw.decode("ascii", errors="ignore"))
            if fields:
                state |= fields
                if fields.get("fix") is False:  # lost fix: forget old position
                    state.pop("lat", None); state.pop("lon", None)
            now = time.time()
            if state.get("lat") is None or now - last_write < interval:
                continue
            last_write = now
            node = store.set_position(name, state["lat"], state["lon"], now)
            if node:
                log.info("%s (%s) <- %.6f, %.6f  sats=%s hdop=%s", name, node,
                         state["lat"], state["lon"], state.get("sats"), state.get("hdop"))
            else:
                log.info("fix %.6f, %.6f but no node named %r heard yet",
                         state["lat"], state["lon"], name)


def main():
    ap = argparse.ArgumentParser(description="Feed base station GPS into the dashboard")
    ap.add_argument("--port", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=9600)
    ap.add_argument("--db", default="station.db", help="dashboard database (default: station.db)")
    ap.add_argument("--name", default="Base", help="long or short name of the node to update")
    ap.add_argument("--interval", type=float, default=5, help="seconds between writes")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    store = Store(args.db)
    while True:  # reconnect if the adapter is unplugged
        try:
            run(args.port, args.baud, store, args.interval, args.name)
        except serial.SerialException as e:
            log.warning("serial error: %s; retrying in 3 s", e)
            time.sleep(3)
        except KeyboardInterrupt:
            break


if __name__ == "__main__":
    main()
