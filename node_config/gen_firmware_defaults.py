#!/usr/bin/env python3
"""Turn a node config YAML into C++ factory defaults for our firmware.

    node_config/gen_firmware_defaults.py <config.yaml> <out.h> ["<long name>" [short name]]

Run at build time by the wildfire-wearable firmware env
(firmware/variants/esp32s3/wildfire_wearable/gen_node_config.py), so a freshly
erased or factory-reset wearable boots already configured as the YAML says,
channel and channel key included. The firmware applies these from its variant
default hooks; settings saved on the board still win.

Applies the same settings configure_node.py would, in the same way:
  - channel_url: its channels replace the defaults, and its LoRa settings replace config.lora, as `meshtastic --seturl` does;
  - config: / module_config: settings, which override the channel URL's LoRa settings.
The node's name comes from the command line, since every wearable gets its own
(flash_wearable.sh builds one firmware per node). The short name defaults to
the long name's initials plus digits ("Node 1" -> N1). With no name, the
firmware's default ("Meshtastic 1a2b") is kept. The YAML's `user:` names are
ignored (main_node_config.yaml's are placeholders); isUnmessagable is used.

The output holds the channel key, BLE PIN and admin keys: keep it in the build
directory, out of git. Rewritten only when its content changes, so an
unchanged config doesn't trigger a rebuild.
"""

import base64
import os
import sys

# Importing compare_node also re-runs this script under the repo's .venv if needed.
from compare_node import load
from google.protobuf.descriptor import FieldDescriptor as FD
from meshtastic.protobuf import apponly_pb2, localonly_pb2

INTS = {FD.TYPE_INT32, FD.TYPE_INT64, FD.TYPE_SINT32, FD.TYPE_SINT64, FD.TYPE_SFIXED32, FD.TYPE_SFIXED64}
UINTS = {FD.TYPE_UINT32, FD.TYPE_UINT64, FD.TYPE_FIXED32, FD.TYPE_FIXED64}
# Firmware globals for each top-level protobuf.
ROOTS = ((localonly_pb2.LocalConfig, "config"), (localonly_pb2.LocalModuleConfig, "moduleConfig"))


def repeated(field):
    # protobuf 6 dropped FieldDescriptor.label for is_repeated.
    return field.is_repeated if hasattr(field, "is_repeated") else field.label == FD.LABEL_REPEATED


def c_enum(field, number):
    """nanopb's C name for an enum value: meshtastic_Config_DeviceConfig_Role_CLIENT."""
    # The Python package is meshtastic.protobuf; the firmware's nanopb one is meshtastic.
    name = field.enum_type.full_name.replace("meshtastic.protobuf.", "meshtastic.", 1)
    return f"{name.replace('.', '_')}_{field.enum_type.values_by_number[number].name}"


def c_bytes(target, data, size_field):
    array = ", ".join(f"0x{b:02x}" for b in data)
    return [f"{{ static const uint8_t v[] = {{{array}}};",
            f"  static_assert(sizeof(v) <= sizeof({target}.bytes), \"{target} too long\");",
            f"  memcpy({target}.bytes, v, sizeof(v)); {target}.{size_field} = sizeof(v); }}"]


def c_scalar(field, target, value):
    """C statements that set one non-repeated, non-message field."""
    if field.type == FD.TYPE_BOOL:
        return [f"{target} = {'true' if value else 'false'};"]
    if field.type == FD.TYPE_ENUM:
        return [f"{target} = {c_enum(field, value)};"]
    if field.type in INTS:
        return [f"{target} = {int(value)};"]
    if field.type in UINTS:
        return [f"{target} = {int(value)}u;"]
    if field.type in (FD.TYPE_FLOAT, FD.TYPE_DOUBLE):
        return [f"{target} = {float(value)!r}f;"]
    if field.type == FD.TYPE_STRING:
        return [c_string(target, value)]
    if field.type == FD.TYPE_BYTES:
        return c_bytes(target, value, "size")
    sys.exit(f"error: {target}: unsupported field type {field.type}")


def c_field(field, target, value):
    """C statements that set one field (repeated, message or scalar) to a protobuf value."""
    if repeated(field):
        if field.type == FD.TYPE_MESSAGE:
            sys.exit(f"error: {target}: repeated messages aren't supported")
        out = [f"static_assert({len(value)} <= sizeof({target}) / sizeof({target}[0]), \"too many {target}\");"]
        for i, item in enumerate(value):
            out += c_scalar(field, f"{target}[{i}]", item)
        return out + [f"{target}_count = {len(value)};"]
    if field.type == FD.TYPE_MESSAGE:
        parent, name = target.rsplit(".", 1)
        return [f"{parent}.has_{name} = true;"] + c_message(value, target)
    return c_scalar(field, target, value)


def c_message(msg, target):
    """C statements that set every field a protobuf message has set (non-default)."""
    out = []
    for field, value in msg.ListFields():
        out += c_field(field, f"{target}.{field.name}", value)
    return out


def from_yaml(field, key, value):
    """A YAML value as the protobuf value for `field`."""
    def one(v):
        if field.type == FD.TYPE_ENUM:
            if isinstance(v, int):
                if v not in field.enum_type.values_by_number:
                    sys.exit(f"error: {key}: {v} isn't a {field.enum_type.name} value")
                return v
            enum = field.enum_type.values_by_name.get(str(v)) or field.enum_type.values_by_name.get(str(v).upper())
            if enum is None:
                names = ", ".join(field.enum_type.values_by_name)
                sys.exit(f"error: {key}: {v!r} isn't one of {names}")
            return enum.number
        if field.type == FD.TYPE_BOOL:
            if isinstance(v, bool):
                return v
            if str(v).lower() in ("true", "false"):
                return str(v).lower() == "true"
            sys.exit(f"error: {key}: {v!r} isn't true or false")
        if field.type == FD.TYPE_BYTES:
            return base64.b64decode(str(v).removeprefix("base64:"))
        if field.type in (FD.TYPE_FLOAT, FD.TYPE_DOUBLE):
            return float(v)
        if field.type == FD.TYPE_STRING:
            return str(v)
        return int(v)
    if repeated(field):
        return [one(v) for v in (value if isinstance(value, list) else [value])]
    return one(value)


def yaml_setting(key, value):
    """("lora", C statements) for one flattened YAML setting such as "lora.channel_num"."""
    section, *path = key.split(".")
    for root, var in ROOTS:
        sec = root.DESCRIPTOR.fields_by_name.get(section)
        if sec is not None:
            break
    else:
        sys.exit(f"error: {key}: no config or module_config section `{section}`")
    desc, target, field = sec.message_type, f"{var}.{section}", None
    for i, name in enumerate(path):
        field = desc.fields_by_name.get(name)
        if field is None:
            sys.exit(f"error: {key}: `{section}` has no setting `{name}`")
        if i < len(path) - 1:
            if field.type != FD.TYPE_MESSAGE:
                sys.exit(f"error: {key}: `{name}` has no sub-settings")
            target, desc = f"{target}.{name}", field.message_type
    if field is None or field.type == FD.TYPE_MESSAGE:
        sys.exit(f"error: {key}: not a single setting")
    return section, c_field(field, f"{target}.{field.name}", from_yaml(field, key, value))


def channel_set(url):
    """The ChannelSet in a meshtastic.org/e/#... URL, decoded as `meshtastic --seturl` does."""
    b64 = url.split("/#")[-1].split("?")[0]
    channels = apponly_pb2.ChannelSet()
    channels.ParseFromString(base64.urlsafe_b64decode(b64 + "=" * (-len(b64) % 4)))
    if not channels.settings:
        sys.exit("error: channel_url has no channels")
    return channels


def c_string(target, value):
    literal = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'snprintf({target}, sizeof({target}), "%s", "{literal}");'


def generate(config_path, names):
    # With no name, a stand-in: main_node_config.yaml's placeholder short name
    # (N{NUMBER}) would fail load()'s length check.
    cfg, wanted, user = load(config_path, names or ["Node"])
    owner_lines = []
    if names:
        owner_lines += [c_string("owner.long_name", user["user.long_name"]),
                        c_string("owner.short_name", user["user.short_name"])]
    if "user.is_unmessagable" in user:
        owner_lines += ["owner.has_is_unmessagable = true;",
                        f"owner.is_unmessagable = {'true' if user['user.is_unmessagable'] else 'false'};"]
    sections = {}   # section -> C statements, in YAML order
    for key, value in wanted.items():
        section, lines = yaml_setting(key, value)
        sections.setdefault(section, []).extend(lines)

    # LoRa: the channel URL's settings replace config.lora wholesale, then the
    # YAML's lora: settings override them.
    lora = []
    channel_lines = []
    if cfg.get("channel_url"):
        channels = channel_set(cfg["channel_url"])
        lora += ["memset(&config.lora, 0, sizeof(config.lora));", "config.has_lora = true;"]
        lora += c_message(channels.lora_config, "config.lora")
        for i, settings in enumerate(channels.settings):
            role = "meshtastic_Channel_Role_PRIMARY" if i == 0 else "meshtastic_Channel_Role_SECONDARY"
            channel_lines += [f"{{ meshtastic_Channel &ch = channels.getByIndex({i});",
                              "  memset(&ch.settings, 0, sizeof(ch.settings));",
                              *("  " + line for line in c_message(settings, "ch.settings")),
                              f"  ch.has_settings = true; ch.role = {role}; }}"]
    lora += sections.pop("lora", [])

    config_lines, module_lines = [], []
    for section, lines in sections.items():
        is_module = section in localonly_pb2.LocalModuleConfig.DESCRIPTOR.fields_by_name
        var = "moduleConfig" if is_module else "config"
        (module_lines if is_module else config_lines).extend([f"{var}.has_{section} = true;", *lines])

    def body(lines):
        return "".join(f"    {line}\n" for line in lines)

    source = os.path.relpath(config_path, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return f"""\
// Generated from {source} (plus secrets.yaml) by
// node_config/gen_firmware_defaults.py at build time. Do not edit or commit:
// it holds the channel key, BLE PIN and admin keys.
#pragma once

#include "mesh/Channels.h"
#include "mesh/NodeDB.h"
#include <stdio.h>
#include <string.h>

#define WILDFIRE_NODE_CONFIG_SOURCE "{source}"

// The node's name, given at build time.
static inline void wildfireDefaultOwner()
{{
{body(owner_lines)}}}

// LoRa: the channel URL's settings, then the YAML's lora: overrides.
static inline void wildfireDefaultLora()
{{
{body(lora)}}}

static inline void wildfireDefaultConfig()
{{
{body(config_lines)}    wildfireDefaultLora();
}}

static inline void wildfireDefaultModuleConfig()
{{
{body(module_lines)}}}

// The channel URL's channels. Channels::initDefaults() has already disabled
// every channel and reset the LoRa preset, so the LoRa settings go in again.
static inline void wildfireDefaultChannels()
{{
{body(channel_lines)}    wildfireDefaultLora();
}}
"""


def main():
    if len(sys.argv) not in (3, 4, 5):
        sys.exit(__doc__)
    config_path, out_path = sys.argv[1:3]
    text = generate(config_path, sys.argv[3:])
    try:
        if open(out_path).read() == text:
            return
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w") as f:
        f.write(text)
    print(f"Wrote {out_path} from {config_path}")


if __name__ == "__main__":
    main()
