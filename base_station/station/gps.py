"""
Base station's own GPS position events
"""

import time
import serial
import pynmea2

port = "/dev/cu.usbserial-A50285BI"
baud = 9600

def line_to_event(line):
    try:
        msg = pynmea2.parse(line)
    except pynmea2.ParseError:
        return None
    # TODO return None if status says no fix
    return {
        "node": f"!{num:08x}",
        "id": packet.get("id"),
        "received_at": time.time(),
        "snr": packet.get("rxSnr"),
        "rssi": packet.get("rxRssi"),
        "hops": hop_start - packet.get("hopLimit", 0) if hop_start is not None else None,
        "source": "real",
        "lat": msg.latitude,
        "lon": msg.longitude,
    }

def read_loop(on_event, stop, port=PORT, baud=BAUD):
    with serial.Serial(port=port, baudrate=baud, timeout=1) as ser:
        while not stop.is_set():
            line = ser.readline().decode("ascii", errors="replace").strip()
            ev = line_to_event(line)
            if ev: 
                on_event(ev)