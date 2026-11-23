#!/usr/bin/env python3
"""Print a node's console log, reconnecting whenever the board resets.

    node_config/serial_log.py [port] [logfile]
    node_config/serial_log.py /dev/ttyACM0 boot.log

A wearable's USB console disappears from the PC at every reset and comes back
as a new device, which ends a normal serial terminal and loses the start of the
boot. This keeps reopening the port, so each boot is shown from its first line.
Ctrl-C to stop. With a logfile, everything is also appended there.

DTR is held high (the USB console drops output while it's low) and RTS low, so
opening the port never resets the board or puts it in download mode. Reset it
with the board's RESET button to watch a boot.
"""

import os
import sys
import time

VENV_PY = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".venv", "bin", "python"))
try:
    import serial
except ImportError:
    if os.path.exists(VENV_PY) and os.path.realpath(sys.executable) != VENV_PY:
        os.execv(VENV_PY, [VENV_PY, *sys.argv])
    sys.exit("error: pyserial not found; run node_config/devboard_bootstrap.sh")

port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyACM0"
log = open(sys.argv[2], "ab") if len(sys.argv) > 2 else None


def note(text):
    line = f"\n--- {time.strftime('%H:%M:%S')} {text} ---\n".encode()
    sys.stdout.buffer.write(line)
    sys.stdout.flush()
    if log:
        log.write(line)


s = None
waiting = False
try:
    while True:
        if s is None:
            try:
                s = serial.Serial()
                s.port, s.baudrate, s.timeout = port, 115200, 0.1
                s.dtr, s.rts = True, False
                s.open()
                note(f"connected to {port}")
                waiting = False
            except (OSError, serial.SerialException):
                s = None
                if not waiting:
                    note(f"waiting for {port}")
                    waiting = True
                time.sleep(0.05)
                continue
        try:
            data = s.read(4096)
        except (OSError, serial.SerialException):
            note("disconnected (board reset or slept)")
            s.close()
            s = None
            continue
        if data:
            sys.stdout.buffer.write(data)
            sys.stdout.flush()
            if log:
                log.write(data)
                log.flush()
except KeyboardInterrupt:
    pass
