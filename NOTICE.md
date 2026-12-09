# Notices

Copyright (C) 2026 Wildfire Mesh GPS Node contributors

This project is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License version 3, or (at your option) any
later version, as published by the Free Software Foundation. See
[LICENSE](LICENSE). It comes with NO WARRANTY.

## Meshtastic firmware

[firmware/](firmware/) is a modified fork of the Meshtastic firmware,
Copyright (C) Meshtastic LLC and contributors, licensed under GPLv3.

- Upstream: https://github.com/meshtastic/firmware
- Our fork, the corresponding source for every wearable binary we distribute:
  https://github.com/mrmcmah/firmware, branch `wildfire/2.7`
- Our changes are listed in
  [firmware/WILDFIRE_CHANGES.md](firmware/WILDFIRE_CHANGES.md), and each
  modified file has a notice at the top.

The wearable build runs
`firmware/variants/esp32s3/wildfire_wearable/gen_node_config.py`, which reads
`node_config/main_node_config.yaml` and `node_config/secrets.yaml` from this
repository to generate the factory defaults compiled into the binary. Those
scripts and config files are part of the corresponding source of the binary.
Anyone who receives a wearable node or a firmware binary from us can ask for
the source of the exact build they received.

## Other GPLv3 components

`base_station/` and `node_config/` use the Meshtastic Python library
(https://github.com/meshtastic/python, GPLv3) and the Meshtastic protobufs
(https://github.com/meshtastic/protobufs, GPLv3).

## Trademark

Meshtastic® is a registered trademark of Meshtastic LLC. This project is
based on Meshtastic but is not affiliated with or endorsed by Meshtastic LLC.
