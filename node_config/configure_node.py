#!/usr/bin/env python3
"""Apply a Meshtastic config YAML to one radio, then verify it with compare_node.py.

    node_config/configure_node.py <config.yaml> <port> ["<long name>" [short name]]
    node_config/configure_node.py node_config/main_node_config.yaml /dev/ttyACM0 "Node 3"
    node_config/configure_node.py node_config/base_config.yaml localhost "Base"

<port> is a serial device (/dev/...) or, for a radio run by meshtasticd such
as a Meshstick, the host meshtasticd listens on (TCP port 4403).

The radio's name comes from the YAML's `user:` block. A name on the command
line overrides it, since wearables share one config but each has its own name;
the short name then defaults to the long name's initials plus digits
("Node 3" -> N3).

The radio's config is read first and only settings that differ from it are
sent: most changes reboot the radio, so each one costs ~15 s. On a freshly
flashed board that's whatever differs from the firmware defaults.

Settings are sent one `meshtastic --set` per command: `--configure` and
multi-setting `--set` batch changes into a settings transaction, and on our
boards (firmware 2.7.15) the transaction's commit never saves, so the changes
vanish at the next reboot. A single `--set` saves immediately. The radio is
then rebooted and compare_node.py reads its config back, so anything that
didn't save is reported.
"""

import os
import subprocess
import sys
import time

# Importing compare_node also re-runs this script under the repo's .venv if needed.
from compare_node import as_cli, check_port, compare, is_host, load, reachable, read_config

MESHTASTIC = os.path.join(os.path.dirname(sys.executable), "meshtastic")
COMPARE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "compare_node.py")
REBOOT_WINDOW = 10   # seconds to watch for a reboot after each command
RETRIES = 3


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
    """Run one CLI command, retrying if the radio is mid-reboot."""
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
            return
        if attempt < RETRIES:
            time.sleep(5)
    sys.exit(f"error: `meshtastic {' '.join(args)}` failed:\n{output}")


def main():
    if len(sys.argv) not in (3, 4, 5):
        sys.exit(__doc__)
    config_path, port = sys.argv[1:3]
    names = sys.argv[3:]

    cfg, wanted, user = load(config_path, names)
    port = check_port(port)
    print(f"Configuring {port}")
    print("  reading current config ...")
    differ = {name for ok, name, _ in compare(cfg, wanted, user, read_config(port)) if not ok}

    # Role first: changing it makes the firmware reset some settings to the
    # new role's defaults (TRACKER sets user.is_unmessagable and
    # telemetry.device_update_interval), so set it, then re-read the radio and
    # send whatever now differs, including any setting the role just reset.
    role_changed = "device.role" in differ
    if role_changed:
        role = as_cli(wanted["device.role"])
        print(f"  device.role = {role}")
        meshtastic(port, "--set", "device.role", role)
        wait_out_reboot(port)
        print("  re-reading config after the role change ...")
        differ = {name for ok, name, _ in compare(cfg, wanted, user, read_config(port)) if not ok}

    # Channel URL next: it also carries LoRa settings, which the individual
    # lora.* settings below then override.
    commands = []
    if "channel_url" in differ:
        commands.append(("channel_url", ["--seturl", cfg["channel_url"]]))
    wanted ={k: v for k, v in wanted.items() if k in differ}
    user = {k: v for k, v in user.items() if k in differ}
    for key, value in wanted.items():
        if isinstance(value, list):
            # A list setting (security.admin_key): `--set <key> 0` clears it,
            # and each further --set appends one entry.
            commands.append((f"{key} = []", ["--set", key, "0"]))
            for item in value:
                item = item if str(item).startswith("base64:") else f"base64:{item}"
                commands.append((f"{key} += {item}", ["--set", key, item]))
        else:
            commands.append((f"{key} = {as_cli(value)}", ["--set", key, as_cli(value)]))
    flags = {"user.long_name": "--set-owner", "user.short_name": "--set-owner-short",
             "user.is_unmessagable": "--set-is-unmessagable"}
    for key, value in user.items():
        if key not in flags:
            sys.exit(f"error: {config_path}: can't set {key}; `user:` takes longName, "
                     "shortName and isUnmessagable")
        commands.append((f"{key} = {as_cli(value)}", [flags[key], as_cli(value)]))

    print(f"  {len(commands)} change(s) to send" if commands else "  already configured")
    for label, args in commands:
        print(f"  {label}")
        meshtastic(port, *args)
        wait_out_reboot(port)

    if commands or role_changed:
        # Reboot before checking, so we read what was saved to flash, not
        # what's only held in memory.
        print("  rebooting to verify ...\n")
        meshtastic(port, "--reboot")
        time.sleep(6)    # the radio restarts ~10 s after --reboot; watch from 6 s on
        wait_out_reboot(port)
    sys.exit(subprocess.run([sys.executable, COMPARE, config_path, port, *names]).returncode)


if __name__ == "__main__":
    main()
