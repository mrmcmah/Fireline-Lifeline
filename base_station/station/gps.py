"""
Base station's own GPS position events
"""

import os
import serial
import pynmea2

PORT = os.environ.get("GPS_PORT", "/dev/cu.usbserial-A50285BI")
BAUD = 9600

def line_to_fix(line):
    try:
        msg = pynmea2.parse(line)
    except pynmea2.ParseError:
        return None
    if not isinstance(msg, pynmea2.GGA) or not msg.gps_qual:
        return None
    return msg.latitude, msg.longitude

def read_loop(on_fix, stop, port=PORT, baud=BAUD):
    while not stop.is_set():
        try:
            with serial.Serial(port=port, baudrate=baud, timeout=1) as ser:
                while not stop.is_set():
                    fix = line_to_fix(ser.readline().decode("ascii", errors="replace").strip())
                    if fix:
                        on_fix(*fix)
        except serial.SerialException as e:
            print(f"[gps] {e}; retrying in 5 s")
            stop.wait(5)