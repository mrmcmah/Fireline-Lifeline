#!/usr/bin/env python3
"""Download the temperature log from the board and save it as CSV.

    ../.venv/bin/python download_log.py [port] [output.csv]
    ../.venv/bin/python download_log.py /dev/ttyUSB0 temps.csv     (defaults)

Sends 'd' to the logger firmware and saves everything between its
BEGIN/END markers (the rotated older log first, then the current one).

The board has no clock: each reading carries only its boot number and seconds
since that boot. This script adds a `timestamp` column (PC local time) for the
readings from the board's current boot, worked out from the PC's clock and
the board's uptime ('s' status). Readings from earlier boots can't be dated
that way, so timestamps already in the output file from an earlier download
are kept. Download at least once per power-on and every reading keeps its
date and time; a reading with no way to date it gets a blank timestamp.
"""

import csv
import os
import re
import sys
import time
from datetime import datetime, timedelta

import serial

port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB0"
out_path = sys.argv[2] if len(sys.argv) > 2 else "temps.csv"
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
BOARD_FIELDS = ["boot", "uptime_s", "temp_c", "rh_pct", "reset_reason"]


def previous_timestamps(path):
    """(boot, uptime_s) -> timestamp from an earlier download into this file."""
    if not os.path.exists(path):
        return {}
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    return {(r["boot"], r["uptime_s"]): r["timestamp"] for r in rows if r.get("timestamp")}


def read_lines(s, until, quiet_secs=3):
    """Lines from the board until `until(line)` is true or it goes quiet."""
    last_data = time.time()
    while time.time() - last_data < quiet_secs:
        raw = s.readline()
        if not raw:
            continue
        last_data = time.time()
        line = raw.decode("utf-8", "replace").rstrip("\r\n")
        yield line
        if until(line):
            return


# DTR/RTS low so opening the port doesn't reset the board.
s = serial.Serial(None, 115200, timeout=2)
s.dtr = False
s.rts = False
s.port = port
s.open()
s.reset_input_buffer()

# The board's current boot and uptime, matched to the PC's clock.
s.write(b"s")
current_boot = boot_start = None
for line in read_lines(s, lambda l: l.startswith("boot ")):
    m = re.match(r"boot (\d+), uptime (\d+)s", line)
    if m:
        current_boot = m.group(1)
        boot_start = datetime.now() - timedelta(seconds=int(m.group(2)))
time.sleep(0.5)
s.reset_input_buffer()   # rest of the status output

s.write(b"d")
lines, inside, header_written = [], False, False
for line in read_lines(s, lambda l: False):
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
if current_boot is None:
    print("warning: no status reply from the board; only timestamps from the old file are kept")

known = previous_timestamps(out_path)
# Fixed columns, not the board's header: a log started by older firmware has a
# 4-column header (no reset_reason) above lines from newer firmware with 5.
rows = [dict(zip(BOARD_FIELDS, values)) for values in csv.reader(lines)
        if values and values[0] != "boot"]
dated = 0
for row in rows:
    key = (row["boot"], row["uptime_s"])
    if row["boot"] == current_boot:
        row["timestamp"] = (boot_start + timedelta(seconds=int(row["uptime_s"]))).strftime(TIME_FORMAT)
    else:
        row["timestamp"] = known.get(key, "")
    dated += bool(row["timestamp"])

with open(out_path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["timestamp", *BOARD_FIELDS], restval="")
    w.writeheader()
    w.writerows(rows)
print(f"Saved {len(rows)} readings to {out_path} ({dated} with a timestamp)")
