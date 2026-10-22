#!/usr/bin/env python3
"""Compare a radio's config with a Meshtastic config YAML. Read-only.

    node/compare_node.py <config.yaml> <port>
    node/compare_node.py node/dev_node_config.yaml /dev/ttyACM0
    node/compare_node.py node/base_config.yaml localhost

<port> is a serial device (/dev/...) or the host meshtasticd listens on.
Prints every setting in the YAML with the radio's value, and exits 1 if any
differ. Settings the radio leaves out are at their protobuf default and are
compared as such.
"""

import sys

# Reuses configure_node's reading and comparison; importing it also re-runs
# this script under the repo's .venv if needed.
from configure_node import as_cli, default_for, differs, flatten, read_config, reachable, is_host, \
    stable_port, yaml, TCP_PORT


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    config_path, port = sys.argv[1:3]

    cfg = yaml.safe_load(open(config_path)) or {}
    wanted = flatten(cfg.get("config"))
    wanted.update(flatten(cfg.get("module_config")))

    if not reachable(port):
        sys.exit(f"error: no such port: {port}" if not is_host(port) else
                 f"error: nothing listening on {port}:{TCP_PORT}; is meshtasticd running?")
    if not is_host(port):
        port = stable_port(port)
    print(f"Reading {port} ...")
    current = read_config(port)
    print(f"Owner: {current['owner']} ({current['owner_short']})\n")

    mismatches = 0
    width = max(map(len, wanted), default=0)
    if cfg.get("channel_url"):
        ok = cfg["channel_url"] == current["channel_url"]
        mismatches += not ok
        print(f"{'ok' if ok else 'MISMATCH':9}{'channel_url':{width}}")
    for key, want in wanted.items():
        have = current.get(key)
        ok = not differs(key, want, have)
        mismatches += not ok
        shown = as_cli(have) if have is not None else f"{as_cli(default_for(key))} (default)"
        print(f"{'ok' if ok else 'MISMATCH':9}{key:{width}}  want {as_cli(want):12} radio {shown}")

    print(f"\n{mismatches} mismatch(es)" if mismatches else "\nAll settings match.")
    sys.exit(1 if mismatches else 0)


if __name__ == "__main__":
    main()
