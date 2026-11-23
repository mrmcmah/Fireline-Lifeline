#!/usr/bin/env python3
"""Download the temperature log from the board and save it as CSV.

    ../.venv/bin/python download_log.py [port] [output.csv]
    ../.venv/bin/python download_log.py /dev/ttyUSB0 temps.csv     (defaults)

Sends 'd' to the logger firmware and saves everything between its
BEGIN/END markers (the rotated older log first, then the current one).
"""

import sys
import time

import serial

port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB0"
out_path = sys.argv[2] if len(sys.argv) > 2 else "temps.csv"

# DTR/RTS low so opening the port doesn't reset the board.
s = serial.Serial(None, 115200, timeout=2)
s.dtr = False
s.rts = False
s.port = port
s.open()
s.reset_input_buffer()
s.write(b"d")

lines, inside, header_written, last_data = [], False, False, time.time()
while time.time() - last_data < 3:
    raw = s.readline()
    if not raw:
        continue
    last_data = time.time()
    line = raw.decode("utf-8", "replace").rstrip("\r\n")
    if line.startswith("=== BEGIN"):
        inside = True
    elif line.startswith("=== END"):
        inside = False
    elif inside:
        if line.startswith("boot,"):
            if header_written:
                continue  # skip the second file's header
            header_written = True
        lines.append(line)
s.close()

if not lines:
    sys.exit("No log received (is the logger firmware running on that port?)")
with open(out_path, "w") as f:
    f.write("\n".join(lines) + "\n")
print(f"Saved {len(lines) - 1} readings to {out_path}")
