#!/usr/bin/env python3
"""Apply a Meshtastic config YAML to one radio, one `meshtastic --set` at a time.

    node/configure_node.py <config.yaml> <port> ["<long name>" [short name]]
    node/configure_node.py node/node_config.yaml /dev/ttyACM0 "Node 3"
    node/configure_node.py node/node_config.yaml localhost "Base"

<port> is a serial device (/dev/...) or, for a radio run by meshtasticd such
as a Meshstick, the host meshtasticd listens on (TCP port 4403).

Without a name, the radio keeps its current name. The short name defaults to
the long name's initials plus digits ("Node 3" -> N3). Runs itself under the
repo's .venv if started with another Python.

Why one setting per command: `--configure` and multi-setting `--set` batch
changes into a settings transaction, and on our boards (firmware 2.7.15) the
transaction's commit never saves, so the changes vanish at the next reboot. A
single `--set` saves immediately.

Only settings that differ from the radio's current values are sent, so re-runs
are quick. After the last change the radio is rebooted and its config read
back, so anything that didn't actually save is reported.
"""

import os
import re
import shutil
import socket
import subprocess
import sys
import time

VENV = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".venv"))
VENV_PY = os.path.join(VENV, "bin", "python")

try:
    import yaml
except ImportError:
    yaml = None
MESHTASTIC = next((p for p in (os.path.join(os.path.dirname(sys.executable), "meshtastic"),
                               shutil.which("meshtastic")) if p and os.path.exists(p)), None)
if yaml is None or MESHTASTIC is None:
    # Started with a Python that lacks our tools: re-run under the repo's venv.
    if os.path.exists(VENV_PY) and os.path.realpath(sys.prefix) != VENV:
        os.execv(VENV_PY, [VENV_PY, *sys.argv])
    sys.exit("error: PyYAML or the meshtastic CLI not found; run node/devboard_bootstrap.sh")
REBOOT_WINDOW = 10   # seconds to watch for a reboot after each command
RETRIES = 3
TCP_PORT = 4403      # meshtasticd's API port


def is_host(port):
    return not port.startswith("/")


def reachable(port):
    """Serial device present, or meshtasticd accepting connections."""
    if not is_host(port):
        return os.path.exists(port)
    try:
        socket.create_connection((port, TCP_PORT), timeout=1).close()
        return True
    except OSError:
        return False


def stable_port(port):
    """Map /dev/ttyACMn to its /dev/serial/by-id link; ACM numbers change on reboot."""
    by_id = "/dev/serial/by-id"
    real = os.path.realpath(port)
    if os.path.isdir(by_id):
        for name in os.listdir(by_id):
            link = os.path.join(by_id, name)
            if os.path.realpath(link) == real:
                return link
    return port


def snake(name):
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def flatten(tree, prefix=""):
    """{"position": {"rxGpio": 44}} -> {"position.rx_gpio": 44}"""
    out = {}
    for key, value in (tree or {}).items():
        path = f"{prefix}{snake(key)}"
        if isinstance(value, dict):
            out.update(flatten(value, path + "."))
        else:
            out[path] = value
    return out


def as_cli(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def wait_out_reboot(port):
    """If the radio reboots after a command, wait until it's back."""
    end = time.time() + REBOOT_WINDOW
    while time.time() < end:
        if not reachable(port):
            while not reachable(port):
                time.sleep(0.5)
            time.sleep(4)   # let it finish booting
            return
        time.sleep(0.2)


def meshtastic(port, *args):
    """Run one CLI command, retrying if the radio is mid-reboot. Returns stdout."""
    for attempt in range(1, RETRIES + 1):
        try:
            result = subprocess.run([MESHTASTIC, "--host" if is_host(port) else "--port", port, *args],
                                    capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired:
            output = "no response after 90 s"
            time.sleep(5)
            continue
        output = result.stdout + result.stderr
        # Over TCP (meshtasticd) the CLI often exits while its heartbeat is
        # still being sent and logs a BrokenPipeError; the command worked.
        errors = [line for line in output.splitlines()
                  if "Error" in line and "Broken pipe" not in line and "BrokenPipeError" not in line]
        if result.returncode == 0 and "Connection timed out" not in output and not errors:
            return output
        if attempt < RETRIES:
            time.sleep(5)
    sys.exit(f"error: `meshtastic {' '.join(args)}` failed:\n{output}")


def read_config(port):
    """Current radio config, flattened, read through the Python API.

    Not --export-config: that also asks for the canned messages, which
    meshtasticd (2.7.26) never answers, and the CLI waits for the reply forever.
    """
    from google.protobuf.json_format import MessageToDict
    from meshtastic.serial_interface import SerialInterface
    from meshtastic.tcp_interface import TCPInterface
    for attempt in range(1, RETRIES + 1):
        try:
            iface = TCPInterface(port) if is_host(port) else SerialInterface(port)
        except Exception as e:  # radio mid-reboot or busy
            error = e
            time.sleep(5)
            continue
        try:
            node = iface.localNode
            current = flatten(MessageToDict(node.localConfig))
            current.update(flatten(MessageToDict(node.moduleConfig)))
            current["channel_url"] = node.getURL()
            current["owner"] = iface.getLongName()
            current["owner_short"] = iface.getShortName()
            return current
        finally:
            # Closing straight after connecting races the library's first
            # heartbeat and prints a BrokenPipeError traceback.
            time.sleep(1)
            iface.close()
    sys.exit(f"error: couldn't read the radio's config: {error}")


def default_for(key):
    """Protobuf default for "section.field". The radio's config leaves out
    settings at their default (0, false, or an enum's first value such as CLIENT)."""
    from meshtastic.protobuf import localonly_pb2
    section, field = key.split(".", 1)
    for root in (localonly_pb2.LocalConfig, localonly_pb2.LocalModuleConfig):
        sec = root.DESCRIPTOR.fields_by_name.get(section)
        if sec is not None and field in sec.message_type.fields_by_name:
            f = sec.message_type.fields_by_name[field]
            return f.enum_type.values_by_number[0].name if f.enum_type else f.default_value
    return None


def differs(key, want, have):
    if have is None:
        have = default_for(key)
    return as_cli(want).lower() != as_cli(have).lower()


def short_from(long_name):
    """"Node 3" -> "N3", "Alpha" -> "Alph"."""
    words = long_name.split()
    short = "".join(w if w.isdigit() else w[0] for w in words) if len(words) > 1 else long_name
    return short[:4]


def main():
    if len(sys.argv) not in (3, 4, 5):
        sys.exit(__doc__)
    config_path, port = sys.argv[1:3]
    long_name = sys.argv[3] if len(sys.argv) >= 4 else None
    short_name = sys.argv[4] if len(sys.argv) == 5 else long_name and short_from(long_name)
    if short_name and len(short_name) > 4:
        sys.exit("error: short name must be 4 characters or fewer")

    cfg = yaml.safe_load(open(config_path)) or {}
    wanted = flatten(cfg.get("config"))
    wanted.update(flatten(cfg.get("module_config")))

    if not reachable(port):
        sys.exit(f"error: no such port: {port}" if not is_host(port) else
                 f"error: nothing listening on {port}:{TCP_PORT}; is meshtasticd running?")
    if not is_host(port):
        port = stable_port(port)
    print(f"Configuring {port}" + (f" as \"{long_name}\" ({short_name})" if long_name else ""))
    print("  reading current config ...")
    current = read_config(port)

    # Channel URL first: it also carries LoRa settings, which the individual
    # lora.* settings below then override.
    changes = []
    if cfg.get("channel_url") and cfg["channel_url"] != current["channel_url"]:
        changes.append(("channel", ["--seturl", cfg["channel_url"]]))
    for key, value in wanted.items():
        if differs(key, value, current.get(key)):
            changes.append((f"{key} = {as_cli(value)}", ["--set", key, as_cli(value)]))
    if long_name and (long_name, short_name) != (current["owner"], current["owner_short"]):
        changes.append(("owner", ["--set-owner", long_name, "--set-owner-short", short_name]))

    if not changes:
        print("Already configured; nothing to change.")
        return

    for label, args in changes:
        print(f"  {label}")
        meshtastic(port, *args)
        wait_out_reboot(port)

    # Reboot before checking, so we read what was saved to flash, not what's
    # only held in memory.
    print("  rebooting to verify ...")
    meshtastic(port, "--reboot")
    time.sleep(6)    # the radio restarts ~10 s after --reboot; watch from 6 s on
    wait_out_reboot(port)
    current = read_config(port)

    problems = [f"{k}: want {as_cli(v)}, radio has {current.get(k)}"
                for k, v in wanted.items() if differs(k, v, current.get(k))]
    if cfg.get("channel_url") and cfg["channel_url"] != current["channel_url"]:
        problems.append("channel_url differs")
    if long_name and (long_name, short_name) != (current["owner"], current["owner_short"]):
        problems.append(f"owner is {current['owner']} ({current['owner_short']})")

    if problems:
        print("MISMATCH after reboot; these settings didn't save:")
        for p in problems:
            print("  " + p)
        sys.exit(1)
    print(f"Done: {len(changes)} change(s) applied and verified after reboot.")


if __name__ == "__main__":
    main()
