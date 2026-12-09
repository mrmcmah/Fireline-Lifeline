# Dev Board Bootstrap — XIAO ESP32S3 + Wio-SX1262

How to take a Seeed **XIAO ESP32S3 + Wio-SX1262** kit from blank to a working
Meshtastic node with an I2C temperature sensor and a UART GPS attached. This
is the prototyping stand-in for the wearable node until the custom PCB under
[hardware/wearable-node/](../hardware/wearable-node/) is built.

Meshtastic ships an official build for this kit (`seeed-xiao-s3`), so **no
custom firmware is needed**. The temperature sensor and GPS are detected
automatically on the pins below.

## Quick start

[devboard_bootstrap.sh](devboard_bootstrap.sh) automates steps 1 and 2 below:

```
docs/devboard_bootstrap.sh
```

It creates `<repo>/.venv` with esptool and the Meshtastic CLI, and downloads
the latest firmware to `<repo>/.firmware/<version>/` (gitignored) and checks
it. It doesn't touch the board. At the end it prints the flash and configure
commands for steps 3 and 4, with the real file paths filled in.

## Hardware

| Item | Notes |
|---|---|
| XIAO ESP32S3 | ESP32-S3, 8MB flash, 8MB PSRAM (N8R8), native USB-Serial/JTAG |
| Wio-SX1262 | SX1262 LoRa radio, attaches via the kit's board-to-board connector |
| LoRa antenna | **Attach before setting a region.** Transmitting without an antenna can damage the SX1262. |
| Temperature sensor | I2C, e.g. MCP9808 (0x18) or BME280 |
| GPS | UART, e.g. u-blox MAX-M10S (9600 baud default) |

## Wiring

| Device | Signal | ESP32-S3 pin | XIAO pad | Connects to |
|---|---|---|---|---|
| Temp sensor | SDA | GPIO5 | D4 | sensor SDA |
| | SCL | GPIO6 | D5 | sensor SCL |
| GPS | TX out | GPIO43 | D6 | GPS **RX** |
| | RX in | GPIO44 | D7 | GPS **TX** |

Both devices also need 3V3 and GND. The GPS lines cross (TX to RX). Most
sensor breakouts include I2C pull-ups; if yours doesn't, add 4.7k from SDA and
SCL to 3V3.

**Keep these pads free:**

- **D8, D9, D10** (GPIO7/8/9): LoRa SPI bus.
- **D0** (GPIO1): the build uses it for battery-voltage sensing and GPS
  standby.

The radio itself uses GPIO38–42 through the board-to-board connector, which
aren't broken out to the XIAO pads.

Pin source: `variants/esp32s3/seeed_xiao_s3/variant.h` in
[meshtastic/firmware](https://github.com/meshtastic/firmware).

## 1. Tooling

Use a Python venv with a current esptool. **Don't use the distro `esptool`
package** (Ubuntu/Debian ship 4.7.0+dfsg): it's missing the ESP32-S3 stub
flasher and fails with `FileNotFoundError: ... stub_flasher_32s3.json`.

```
sudo apt remove esptool        # if installed
python3 -m venv .venv
source .venv/bin/activate
pip install esptool meshtastic
rehash                         # zsh: forget any cached /usr/bin/esptool path
which esptool                  # should point into .venv/bin
```

Check that the board responds:

```
esptool --port /dev/ttyACM0 chip-id
esptool --port /dev/ttyACM0 flash-id   # expect "Detected flash size: 8MB"
```

If esptool can't connect, hold the **B** (boot) button while plugging in the
USB cable, then retry.

## 2. Get the firmware

Download `firmware-esp32s3-<version>.zip` from the
[Meshtastic releases](https://github.com/meshtastic/firmware/releases) page
and extract the `seeed-xiao-s3` files:

```
unzip firmware-esp32s3-<version>.zip '*seeed-xiao-s3*'
```

You need:

- `firmware-seeed-xiao-s3-<version>.factory.bin`: bootloader, partition table
  and firmware in one image, written at `0x0`
- `littlefs-seeed-xiao-s3-<version>.bin`: filesystem image, written at the
  `spiffs` partition offset

The `.mt.json` file in the same bundle lists the partition offsets and an MD5
for each file. Check the files with `md5sum` before flashing.

This board was first bootstrapped with **v2.7.26.54e0d8d**, where the
filesystem partition is at `0x670000`. Confirm the offset in `.mt.json` for
newer releases.

## 3. Flash

```
esptool --port /dev/ttyACM0 erase-flash
esptool --port /dev/ttyACM0 write-flash \
    0x0      firmware-seeed-xiao-s3-<version>.factory.bin \
    0x670000 littlefs-seeed-xiao-s3-<version>.bin
```

`erase-flash` wipes all settings and keys on the board. It's only needed for
a first install or a clean start. For upgrades, the
[web flasher](https://flasher.meshtastic.org) (Chrome/Edge, choose "Seeed
XIAO ESP32S3") can update in place and keep settings.

**If the node doesn't come up after flashing:** esptool's default RTS reset
can leave this board sitting in the bootloader. Meshtastic will then time out
and the serial port stays silent. Reset it with a watchdog reset instead, or
unplug and replug the USB cable:

```
esptool --port /dev/ttyACM0 --before no-reset --after watchdog-reset chip-id
```

## 4. Configure

Check that the node is up:

```
meshtastic --port /dev/ttyACM0 --info
```

You should see `"hwModel": "SEEED_XIAO_S3"` and `"region": "UNSET"`.

With the antenna attached, set the region. The radio stays off until you do,
and the board reboots afterwards:

```
meshtastic --port /dev/ttyACM0 --set lora.region US
```

Turn on temperature reporting (interval in seconds):

```
meshtastic --port /dev/ttyACM0 \
    --set telemetry.environment_measurement_enabled true \
    --set telemetry.environment_update_interval 300
```

GPS is enabled by default in this build (`"gpsMode": "ENABLED"`).

All nodes on the mesh, including the MeshStick base node, must share the same
region, modem preset (default `LONG_FAST`) and channel. See
[software_stack.md](software_stack.md).

## 5. Verify the sensors

Stream the device log:

```
meshtastic --port /dev/ttyACM0 --noproto
```

What to look for:

- **I2C sensor:** the boot-time I2C scan should report the sensor, e.g. an
  MCP9808 at 0x18. Telemetry packets with temperature should follow at the
  configured interval.
- **GPS:** with no GPS wired, the log cycles through
  `[GPS] Trying ...` probes and `No GNSS Module (baudrate N)` warnings. That's
  expected. With the MAX-M10S wired, the probes stop once it's detected. The
  first fix takes a few minutes and needs a view of the sky.

Positions and temperatures also show up in the Meshtastic phone app after
pairing over BLE.

## When this stops being enough

Custom firmware, or more precisely a custom Meshtastic board definition, is
only needed if:

- a sensor isn't in Meshtastic's supported list (see `src/detect/ScanI2C.h`),
- the pins differ from the table above, as they will on the custom wearable
  PCB with its E22-900M22S module, or
- the node needs behavior Meshtastic doesn't provide.

A board definition is a short pin-map header plus a PlatformIO environment in
a fork of `meshtastic/firmware`, built with PlatformIO. It isn't a rewrite.
