#!/usr/bin/env python3
"""Compare a radio's config with a Meshtastic config YAML. Read-only.

    node/compare_node.py <config.yaml> <port> ["<long name>" [short name]]
    node/compare_node.py node/main_node_config.yaml /dev/ttyACM0
    node/compare_node.py node/base_config.yaml localhost

<port> is a serial device (/dev/...) or the host meshtasticd listens on.
Prints every setting in the YAML with the radio's value, and exits 1 if any
differ. Settings the radio leaves out are at their protobuf default and are
compared as such. The `user:` block is checked against the radio's owner; a
name given on the command line overrides the YAML's (wearables share one
config, but each has its own name). Runs itself under the repo's .venv if
started with another Python.

Values written `!secret <name>` in the YAML come from node/secrets.yaml, which
isn't in git; copy node/secrets.example.yaml to make it.
"""

import os
import re
import socket
import sys
import time

VENV = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".venv"))
VENV_PY = os.path.join(VENV, "bin", "python")

try:
    import meshtastic  # noqa: F401
    import yaml
except ImportError:
    # Started with a Python that lacks our tools: re-run under the repo's venv.
    if os.path.exists(VENV_PY) and os.path.realpath(sys.prefix) != VENV:
        os.execv(VENV_PY, [VENV_PY, *sys.argv])
    sys.exit("error: PyYAML or the meshtastic package not found; run node/devboard_bootstrap.sh")
RETRIES = 3
TCP_PORT = 4403      # meshtasticd's API port
SECRETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "secrets.yaml")
# Per-node keys the firmware generates; sharing them between nodes breaks DMs.
NEVER_SET = {"security.private_key", "security.public_key"}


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


def check_port(port):
    """Exit unless the port is there; returns a name for it that survives reboots."""
    if not reachable(port):
        sys.exit(f"error: no such port: {port}" if not is_host(port) else
                 f"error: nothing listening on {port}:{TCP_PORT}; is meshtasticd running?")
    if is_host(port):
        return port
    # /dev/ttyACMn numbers change on reboot; the /dev/serial/by-id link doesn't.
    by_id = "/dev/serial/by-id"
    real = os.path.realpath(port)
    if os.path.isdir(by_id):
        for name in os.listdir(by_id):
            link = os.path.join(by_id, name)
            if os.path.realpath(link) == real:
                return link
    return port


def flatten(tree, prefix=""):
    """{"position": {"rxGpio": 44}} -> {"position.rx_gpio": 44}"""
    out = {}
    for key, value in (tree or {}).items():
        path = prefix + re.sub(r"(?<!^)(?=[A-Z])", "_", key).lower()
        if isinstance(value, dict):
            out.update(flatten(value, path + "."))
        else:
            out[path] = value
    return out


def load(config_path, names=()):
    """The YAML; its config + module_config settings, flattened; and its
    `user:` block, flattened, with any [long name [short name]] applied."""
    secrets = None

    def secret(loader, node):
        nonlocal secrets
        name = loader.construct_scalar(node)
        if secrets is None:
            if not os.path.exists(SECRETS):
                sys.exit(f"error: {config_path} uses !secret but {SECRETS} doesn't exist; "
                         "copy secrets.example.yaml to it and fill it in")
            secrets = yaml.safe_load(open(SECRETS)) or {}
        if name not in secrets:
            sys.exit(f"error: no `{name}` in {SECRETS}")
        return secrets[name]

    class Loader(yaml.SafeLoader):
        pass
    Loader.add_constructor("!secret", secret)
    cfg = yaml.load(open(config_path), Loader=Loader) or {}
    user = flatten(cfg.get("user"), "user.")
    if names:
        user["user.long_name"] = names[0]
        user["user.short_name"] = names[1] if len(names) > 1 else short_from(names[0])
    if len(str(user.get("user.short_name", ""))) > 4:
        sys.exit("error: short name must be 4 characters or fewer")
    wanted = {**flatten(cfg.get("config")), **flatten(cfg.get("module_config"))}
    if NEVER_SET & wanted.keys():
        sys.exit(f"error: {config_path}: {', '.join(sorted(NEVER_SET & wanted.keys()))} must not "
                 "be set; each node generates its own")
    return cfg, wanted, user


def as_cli(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def same(key, want, have):
    """YAML value vs radio value: numbers by value (0 == 0.0), names exactly,
    anything else (enums, booleans) ignoring case."""
    if key in ("user.long_name", "user.short_name"):
        return str(want) == str(have)
    if isinstance(want, list) or isinstance(have, list):
        # Keys: the CLI writes them "base64:...", the radio reports bare base64.
        def keys(v):
            return sorted(str(x).removeprefix("base64:") for x in (v or []))
        return keys(want) == keys(have)
    try:
        return float(as_cli(want)) == float(as_cli(have))
    except ValueError:
        return as_cli(want).lower() == as_cli(have).lower()


def short_from(long_name):
    """"Node 3" -> "N3", "Alpha" -> "Alph"."""
    words = long_name.split()
    short = "".join(w if w.isdigit() else w[0] for w in words) if len(words) > 1 else long_name
    return short[:4]


def read_config(port):
    """Current radio config, flattened, read through the Python API.

    Not --export-config: that also asks for the canned messages, which
    meshtasticd (2.7.26) never answers, and the CLI waits for the reply forever.
    """
    from google.protobuf.json_format import MessageToDict
    from meshtastic.serial_interface import SerialInterface
    from meshtastic.tcp_interface import TCPInterface
    for _ in range(RETRIES):
        try:
            iface = TCPInterface(port) if is_host(port) else SerialInterface(port)
        except Exception as e:  # radio mid-reboot or busy
            error = e
            time.sleep(5)
            continue
        try:
            node = iface.localNode
            current = {**flatten(MessageToDict(node.localConfig)), **flatten(MessageToDict(node.moduleConfig))}
            current["channel_url"] = node.getURL()
            user = (iface.getMyNodeInfo() or {}).get("user", {})
            current.update(flatten(user, "user."))
            current.setdefault("user.is_unmessagable", False)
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


def compare(cfg, wanted, user, current):
    """(ok, name, detail) for channel_url and every user/config setting."""
    rows = []
    if cfg.get("channel_url"):
        rows.append((cfg["channel_url"] == current["channel_url"], "channel_url", ""))
    for key, want in {**user, **wanted}.items():
        have = current.get(key)
        shown = as_cli(have) if have is not None else f"{as_cli(default_for(key))} (default)"
        rows.append((same(key, want, have if have is not None else default_for(key)), key,
                     f"want {as_cli(want):12} radio {shown}"))
    return rows


def main():
    if len(sys.argv) not in (3, 4, 5):
        sys.exit(__doc__)
    config_path, port = sys.argv[1:3]

    cfg, wanted, user = load(config_path, sys.argv[3:])
    port = check_port(port)
    print(f"Reading {port} ...\n")
    rows = compare(cfg, wanted, user, read_config(port))

    width = max(len(name) for _, name, _ in rows) if rows else 0
    for ok, name, detail in rows:
        print(f"{'ok' if ok else 'MISMATCH':9}{name:{width}}  {detail}".rstrip())
    mismatches = sum(not ok for ok, _, _ in rows)
    print(f"\n{mismatches} mismatch(es)" if mismatches else "\nAll settings match.")
    sys.exit(1 if mismatches else 0)


if __name__ == "__main__":
    main()
