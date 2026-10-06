# Wearable Node System Plan

What the wearable node is, what it has to do, and how it should be configured
to work with the base station. For the overall architecture see
[software_stack.md](software_stack.md). For the base station side see
[../base_station/docs/fts_system_plan.md](../base_station/docs/fts_system_plan.md).

**Guiding rule: stock Meshtastic wherever possible.** The node runs an
official, unmodified Meshtastic release. Features are set through Meshtastic
configuration, not code. The PCB is wired to match a board Meshtastic already
supports so that the stock firmware runs on it as-is. Anything stock
Meshtastic can't do is either dropped, done in hardware, or handled on the
base station.

## 1. What the node does

Each firefighter wears one node. It:

- reports its **GPS position** and **ambient temperature and humidity** over a
  915 MHz LoRa mesh;
- **relays** other nodes' packets, so a firefighter out of direct range of the
  vehicle still reaches the base station through teammates;
- sends an **emergency alert** when its panic button is pressed;
- sounds a **retreat buzzer** when the base station calls a retreat;
- lets a phone **pair over BLE** and use the Meshtastic app as a fallback map
  when the base station is down (Tier 3 in
  [software_stack.md](software_stack.md#resilience--failure-modes)).

There is no screen. The interface is a status LED, a panic button, a
buzzer, and a battery-check button with three battery LEDs.

```
                 ┌──────────────── 3.3 V rail ────────────────┐
LiFePO4 18650 ─▶ switch ─▶ TPS63020 buck-boost                 │
      ▲                       ▲ EN ◀── TPS3839 UV cutoff       │
USB-C ─▶ charger IC ──────────┘                                ▼
   └── D+/D- ──────────────────────────────▶ ESP32-S3-WROOM-1-N8R8 (stock Meshtastic)
                                               │ SPI   ─▶ Wio-SX1262 ─▶ 915 MHz whip
                                               │ UART  ─▶ MAX-M10S GPS ─▶ active patch
                                               │ I2C   ─▶ SHT45 temp/humidity
                                               │ I2C   ─▶ battery monitor
                                               │ GPIO  ─▶ panic button, buzzer, status LED

battery ─▶ check button ─▶ 2 comparators ─▶ red / yellow / green LEDs   (hardware only, no MCU)
```

## 2. Requirements

From Appendix A of the proposal
([Proposals/15_Firefighter.docx](Proposals/15_Firefighter.docx)).

| Requirement | Target | Importance |
|---|---|---|
| Position latency to base station | < 30 s | Fundamental (will) |
| Works without line of sight to base | multi-hop relay | Fundamental (expect) |
| Battery life | ≥ 16 h continuous (one shift) | Fundamental (will) |
| Link range per hop | ≥ 2.5 mi line of sight, ≥ 0.25 mi dense forest, ≥ 90 % delivery over 100 packets | Fundamental (expect) |
| Heat | Operating at 200 °F for 15 min and 140 °F for 60 min | Fundamental (expect) |
| Dust and water | IP54 | Fundamental (expect) |
| Temperature and humidity reported with position | yes | Fundamental (expect) |
| Weight / size | < 200 g, ≤ 5 in³ (shoulder-strap mount) | Important (expect) |
| Unit cost | ≤ $200 | Important (will) |
| Emergency alert from the firefighter | panic button | Important (expect) |
| Retreat buzzer called from the base station | yes | Important (expect) |
| Immobility (man-down) detection | yes | Important (stretch) |
| Fully sealed enclosure | yes | Optional (stretch) |

Stakeholder input that shapes these:

- **DNR (Michigan):** weight and simplicity matter most. Humidity below 20 % is
  "one of the major factors in fire growth," so humidity matters as much as
  temperature. Ambient ranges from below 0 °F to above 100 °F, typically
  70–90 °F. Crews work in teams, and forward observers can be up to 2 miles
  out on their own. Their current vehicle trackers are cellular and lag up
  to an hour with no service.
- **BCWS:** crews ignore wearables that aren't simple. Shifts are 12–16 h.
- **Proposal review:** keep it simple. No screen on the node.

## 3. Hardware

The KiCad project is [hardware/wearable-node/](../hardware/wearable-node/), split
into hierarchical sheets: Processor, LoRa, GPS, Sensors, PowerSupply, USB and
Indicators. The current BOM is [BOM.xlsx](BOM.xlsx) and the power budget is in
[Power_budget/](Power_budget/).

| Block | Part | Interface | Notes |
|---|---|---|---|
| MCU | **ESP32-S3-WROOM-1-N8R8** | n/a | 8 MB flash + 8 MB PSRAM, to match the stock XIAO S3 firmware (Section 4). Rated to 85 °C |
| LoRa | **Seeed Wio-SX1262** (114993390) | SPI | SX1262, +22 dBm, TCXO, U.FL. Same module as the dev kit |
| LoRa antenna | 900 MHz whip, SMA, via U.FL pigtail | n/a | Linx ANT-916-CW-HW-SMA |
| GPS | u-blox MAX-M10S, bare module on the PCB | UART | Stock firmware detects M10 and sets its power-save mode itself |
| GPS antenna | Embedded active patch (Inpaq GPS299N class) | n/a | Replaced the Proxicast vehicle puck. Saves ~10–16 mA and most of the weight |
| Temp/humidity | Sensirion SHT45, bare part with PTFE cover | I2C, 0x44 | Detected automatically by stock firmware |
| Battery monitor | I2C fuel gauge or power monitor that Meshtastic detects (e.g. MAX17048) | I2C | **New.** The stock XIAO S3 firmware has no battery ADC pin (Section 4) |
| Battery | Zeus PCIFR18650-1500, LiFePO4, 1500 mAh, 3.2 V | n/a | LiFePO4 for thermal-runaway margin near fire |
| Charger | TI BQ25171-Q1 | USB-C VBUS | **Chemistry setting needs checking**, see Section 8 |
| Regulator | TI TPS63020-Q1 buck-boost, 3.3 V | n/a | Holds 3.3 V across the whole cell range |
| UV cutoff | TI TPS3839L30 | drives TPS63020 EN | Disconnects the load at ~2.63 V |
| USB | GCT USB4085-GF-A USB-C + USBLC6-2SC6 ESD | native USB | Charging and flashing/serial over one port |
| Panic button | 12 mm momentary, IP65 | GPIO, active-low | |
| Buzzer | Active piezo, 85 dB, 12 mA | GPIO, high = on | No PWM needed |
| Status LED | 1 × 0805 at 3 mA | GPIO 48 | Stock firmware drives it |
| Battery gauge | Momentary button + comparator with built-in reference (e.g. TI TLV3012, ×2) + 3 × 0805 LEDs | none (analog) | Hardware only, see below |
| Power switch | Mini rocker | inline with the battery | |

**Battery gauge:** a hardware-only, 3-LED bar so firmware can stay stock.
Pressing a momentary "battery check" button powers two comparators that
compare the battery voltage (through resistor dividers) against two
thresholds:

| LEDs lit | Meaning |
|---|---|
| Red + yellow + green | High (> ~40 %) |
| Red + yellow | Medium (~15–40 %) |
| Red only | Low (< ~15 %), recharge or swap |

The red LED lights whenever the button is pressed, which also shows the
circuit works. The circuit draws nothing when the button isn't pressed;
always-on LEDs at 3 mA each would cost up to 9 mA, over a third of the
typical budget. LiFePO4 voltage is nearly flat over most of the charge, so
**set the two thresholds from a discharge curve measured on our cell at our
load**, not from a generic table. Expect the steps to sit within a few tenths
of a volt of each other, so use 1 % resistors.

**Thermal:** no IC on the board is rated above 85 °C, and LiFePO4 discharge is
limited to about 60 °C, so the node can't run at a 200 °F (93 °C) ambient
directly. It has to keep its internal temperature down for the 15-minute
exposure through insulation, thermal mass, or mounting under the outer layer.
Treat this as an enclosure requirement and test it in the heat chamber.

## 4. Firmware: stock Meshtastic on a XIAO S3–compatible board

### Why the XIAO S3 firmware

Our development kit, the Seeed XIAO ESP32-S3 + Wio-SX1262, is an officially
supported Meshtastic board (`seeed-xiao-s3`, release level). If the custom PCB
uses the same MCU class, the same LoRa module and the same pins, we can flash
the official `seeed-xiao-s3` release binary and never build firmware
ourselves. Firmware updates are then just flashing the next official release.

Two things in that firmware target drive the hardware:

- **It's built for 8 MB flash with PSRAM.** The ESP32-S3-WROOM-1-**N4** on the
  current BOM (4 MB, no PSRAM) won't run it. Use the **N8R8** module. Its
  octal PSRAM occupies GPIO 33–37, which the pin map below doesn't use.
- **It has no battery ADC pin.** Stock firmware won't read a resistor divider
  on this board. Instead, put an I2C battery monitor on the bus. Meshtastic
  scans I2C at boot and picks up supported gauges automatically (MAX17048 at
  0x36 is supported; INA219/INA226-class monitors can be selected with
  `power.device_battery_ina_address`). LiFePO4's flat discharge curve makes a
  Li-ion gauge's percentage unreliable, so use the reported **voltage** and
  convert it to a LiFePO4 level on the base station.

### Pin map

Taken from Meshtastic's
[`variants/esp32s3/seeed_xiao_s3/variant.h`](https://github.com/meshtastic/firmware/tree/master/variants/esp32s3/seeed_xiao_s3)
(checked against firmware master, Oct 2026). These pins are fixed by the
stock firmware. Re-check them against the release we flash before
finalizing the PCB.

| Function | ESP32-S3 GPIO | Notes |
|---|---|---|
| LoRa SCK / MISO / MOSI | 7 / 8 / 9 | |
| LoRa CS | 41 | |
| LoRa RESET | 42 | |
| LoRa DIO1 (IRQ) | 39 | |
| LoRa BUSY | 40 | |
| LoRa RF switch | 38 (RXEN) + DIO2 | Wire the Wio-SX1262 exactly as the XIAO kit's LoRa board does |
| LoRa TCXO | DIO3, 1.8 V | |
| GPS UART (ESP RX / TX) | 44 / 43 | GPS TX → GPIO 44, GPS RX ← GPIO 43 |
| GPS standby | 1 | Defined for the kit's L76K GPS. Leave unconnected on the MAX-M10S unless testing shows a use |
| I2C SDA / SCL | 5 / 6 | SHT45 and battery monitor |
| Status LED | 48 | Active high |
| User button | 21 | Stock actions: **long press = shut down**, multi-press = mute notifications. Don't put the panic button here |
| Panic button | free GPIO, e.g. 2 | Read by the Detection Sensor module (pin set in config) |
| Buzzer | free GPIO, e.g. 4 | Driven by the External Notification module (pin set in config) |
| Boot / flashing | GPIO 0 + EN | Add a BOOT pad or button so a bricked board can be reflashed over USB |

Avoid the strapping pins (0, 3, 45, 46) for the panic button and buzzer.

### Features: stock vs. not

| Feature | How (stock) | Custom work |
|---|---|---|
| Position reports | Position broadcast, fixed 30 s interval | None |
| GPS power-save | Firmware detects the M10 and configures its power management over UBX | None. Confirm on the dev kit with the MAX-M10S breakout on GPIO 43/44 |
| Temperature + humidity | Environment telemetry, SHT4x auto-detected | None |
| Battery level | Device telemetry from the I2C battery monitor | None in firmware. The bridge maps voltage to a LiFePO4 level |
| Multi-hop relay | Managed flooding, hop limit 3 | None |
| Panic button | Detection Sensor module: watches a GPIO, sends a text alert on press | None. The bridge turns the alert into a CoT emergency |
| Retreat buzzer | External Notification module: buzzes when a message with the alert bell arrives; `nag_timeout` sets how long | None. The base station sends the retreat message |
| BLE fallback | Built in, fixed PIN pairing | None |
| Status LED | Built in on GPIO 48 | None |
| 3-tier battery LEDs | Not in stock firmware | **Done in hardware** (Section 3), so no firmware involvement |
| Different buzzer patterns (ack chirp vs. retreat) | Not in stock firmware | **Dropped.** One buzzer behavior: retreat |
| BLE only after a button press | Not in stock firmware | **Dropped.** BLE stays enabled; see the power note in Section 6 |
| Immobility detection (stretch) | Not built in for this use | Out of scope unless it can be done without custom firmware |

The headers in [Interface/](Interface/) were written for custom firmware.
With stock Meshtastic, `lora_interface.h`, `packet.h` and `node_io.h` are
replaced by Meshtastic itself. Keep `gps_interface.h` and
`temp_hum_sensor.h` only as bench-test helpers for the bare parts, or retire
them (Section 8).

## 5. Meshtastic configuration

Every node (and the MeshStick) must share the same region, preset and channel,
or they won't hear each other. Set this up once on one node, export it with
`meshtastic --export-config > node.yaml`, and load it onto the others with
`--configure node.yaml`. Then change only the owner names per node.

### Radio and device

| Setting | Value | Why |
|---|---|---|
| `lora.region` | `US` | 902–928 MHz |
| `lora.modem_preset` | `MEDIUM_FAST` (SF9 / 250 kHz) | 0.18 s per packet instead of 0.64 s with LongFast. Keeps channel use at ~9–15 % for 5 nodes. Costs ~5 dB per hop; multi-hop has to make that up. Confirm in forest tests |
| `lora.tx_power` | 22 dBm (max) | Range is the preset's trade, not the power's |
| `lora.hop_limit` | 3 (default) | Raise only if field tests show crews spread beyond 3 hops |
| Primary channel | Shared name + random PSK | Encrypts traffic. **Required:** the Detection Sensor module won't send on the default public channel |
| `device.role` | `CLIENT` | Relays for others. Don't use `CLIENT_MUTE`, which stops relaying |
| Owner long name / short name | Unique per node, e.g. crew position + number | The Webmap keys markers on callsign; duplicates overwrite each other |
| `bluetooth.mode` | `FIXED_PIN` | Pairing without a screen to show a random PIN |
| `power.is_power_saving` | true | MCU light sleep; radio and GPS stay on |
| `power.min_wake_secs` | 1 | The 10 s default keeps the MCU awake almost all the time with 5 nodes talking |

### Position and telemetry

| Setting | Value | Why |
|---|---|---|
| `position.position_broadcast_secs` | 30 | Matches the power budget |
| `position.position_broadcast_smart_enabled` | false | A fixed interval keeps "stale" timing predictable |
| `position.gps_update_interval` | 30 or less | Fresh fix for each report |
| `telemetry.environment_measurement_enabled` | true | SHT45 temperature and humidity |
| `telemetry.environment_update_interval` | 60 | Humidity changes slowly |
| `telemetry.device_update_interval` | 300 | Battery level for the base station |

### Panic button (Detection Sensor module)

| Setting | Value |
|---|---|
| `detection_sensor.enabled` | true |
| `detection_sensor.monitor_pin` | panic button GPIO (e.g. 2) |
| `detection_sensor.use_pullup` | true |
| `detection_sensor.detection_trigger_type` | `FALLING_EDGE` (button pulls low) |
| `detection_sensor.name` | `PANIC` |
| `detection_sensor.minimum_broadcast_secs` | 5 (debounce repeated presses) |
| `detection_sensor.state_broadcast_secs` | 0 (no periodic state messages) |
| `detection_sensor.send_bell` | **false**, so one firefighter's panic doesn't sound every buzzer like a retreat |

### Retreat buzzer (External Notification module)

| Setting | Value |
|---|---|
| `external_notification.enabled` | true |
| `external_notification.output_buzzer` | buzzer GPIO (e.g. 4) |
| `external_notification.active` | true (drive high = on) |
| `external_notification.alert_bell_buzzer` | true: buzz on any message containing the bell character |
| `external_notification.alert_message_buzzer` | false: ordinary messages stay silent |
| `external_notification.nag_timeout` | e.g. 60 s |

The stock user button (GPIO 21) can **mute** external notifications, and a
muted node won't sound the next retreat. Leaving GPIO 21 unpopulated, or
recessed so it can't be pressed by accident, keeps a wearer from silencing
retreats.

The base station calls a retreat by sending a channel message that contains
the bell character (`\a`), for example from the bridge or with
`meshtastic --host localhost --sendtext $'\aRETREAT'`.

Verify on the dev kit before relying on any of these:
- power saving actually light-sleeps the ESP32-S3 while the SX1262 keeps
  receiving and relaying (the power budget assumes it);
- the GPS probe identifies the MAX-M10S on the XIAO S3 build, which is set up
  for the L76K;
- a panic press reaches the base station as a text message with the
  configured name.

## 6. Power budget

From the proposal (Appendix F): 5 nodes reporting every 30 s, MediumFast at
+22 dBm, each node sending 3 packets per interval typical (own + 2 relays) and
5 worst case. The receiver is always on so the node can relay.

| Scenario | Battery life | vs. 16 h requirement |
|---|---|---|
| Typical | 41.6 h | 2.6× |
| Worst case (GPS continuous under canopy, more relays, phone connected 10 %, cell derated) | 17 h | 1.06× |

The worst case only just clears the requirement. Changes from going fully
stock that need re-checking in the budget:

- **BLE is always enabled** instead of off until a button press. Idle BLE
  advertising costs less than a connected phone, but it isn't zero. Measure
  it on the dev kit.
- **N8R8 instead of N4:** PSRAM adds a small standby current.
- **Battery monitor:** adds tens of µA at most (check the chosen part).
- **Battery gauge:** draws only while the check button is held, so it's
  negligible.

[Power_budget_NEW.xlsx](Power_budget/Power_budget_NEW.xlsx) gives 49 h typical
and 21.5 h worst case because it doesn't include BLE. Use the proposal
numbers until the budget is redone with the changes above.

## 7. Bring-up and testing

Order follows the milestones: each subsystem alone, then the mesh, then the
assembled PCB. Steps 1–6 run on the dev kit with stock firmware.

1. **Flash stock firmware.** Flash the official `seeed-xiao-s3` release onto
   the XIAO kit (web flasher or `esptool`), load the Section 5 config, and
   confirm two kits see each other and the MeshStick
   (`meshtastic --host localhost --nodes` on the base station).
2. **GPS.** MAX-M10S breakout wired to GPIO 43/44. Confirm the firmware
   detects it as an M10, then measure time to first fix and position error
   **in the open and under tree cover**. Expect 2–10 m error under canopy.
3. **SHT45.** Breakout on I2C (GPIO 5/6). Readings appear in environment
   telemetry. Repeatability: N readings under the same conditions, report the
   spread.
4. **Panic and retreat.** Button on GPIO 2, buzzer on GPIO 4. A press arrives
   at the base station as a `PANIC` alert. A bell message from the base
   station sounds every node's buzzer.
5. **Range.** Two nodes at increasing distance, line of sight and in forest,
   ≥ 100 packets per point. Pass is ≥ 90 % delivery at 2.5 mi line of sight and
   0.25 mi forest. Record RSSI and SNR.
6. **Multi-hop and failover (Milestone 2).** Three nodes with the far node out
   of range of the base station. Its packets must arrive via the middle node.
   Then remove a node and confirm traffic reroutes.
7. **Latency.** Time from a node's report to the marker updating in FTS, over 1
   and 2 hops. Must be < 30 s.
8. **Assembled PCB.** Rails, charging, UV cutoff, battery gauge thresholds
   (sweep a bench supply in place of the cell). Flash the **same stock
   binary** as the dev kit and repeat steps 1–4. Measure the real average
   current and compare it with the budget.
9. **Heat chamber.** 200 °F for 15 min and 140 °F for 60 min while running.
   Log internal and battery temperature. This test is dry and doesn't
   reproduce radiant heat or embers; state that limit in the results.
10. **Battery run-down.** Full shift on one charge with the deployment config.

## 8. Decisions

### Closed

- **Firmware:** stock Meshtastic, official `seeed-xiao-s3` release, no
  custom build (Section 4).
- **LoRa module:** Seeed Wio-SX1262.
- **Battery chemistry:** LiFePO4 18650 (Zeus PCIFR18650-1500).
- **Sensor:** SHT45 for temperature and humidity (replaced the MCP9808).
- **GPS antenna:** embedded active patch instead of the Proxicast puck.
- **Radio preset:** MediumFast, pending forest range tests.
- **Battery LEDs:** 3-LED bar driven by comparators on a check button,
  hardware only.
- **Dropped to stay stock:** multiple buzzer patterns, button-gated BLE.

### Follow-ups from these decisions

- **Schematic still shows the E22-900M22S.** Replace it with the Wio-SX1262
  and wire it per the pin map in Section 4, copying the XIAO kit's LoRa board
  for the RF switch and TCXO.
- **MCU module:** change the BOM and schematic from WROOM-1-N4 to N8R8.
- **Battery monitor:** pick an I2C part Meshtastic supports, add it to the
  BOM and schematic, and remove the MCU's battery ADC divider.
- **Battery gauge:** move the three battery LEDs off the MCU GPIOs onto the
  comparator circuit, add the check button, and set the thresholds once
  the cell's discharge curve is measured.
- **Interface headers:** retire `packet.h`, `lora_interface.h` and
  `node_io.h`, and decide whether to keep `gps_interface.h` and
  `temp_hum_sensor.h` as bench-test code.
- **GPS module form:** the BOM still lists the SparkFun breakout (I2C over
  Qwiic). Production is the bare module on UART; the breakout is for
  development only.

### Open

- **Charger vs. LiFePO4.** The BOM describes the BQ25171-Q1's VSET range as
  3.80–4.35 V per cell. LiFePO4 must charge to 3.6 V, and charging it to Li-ion
  voltages damages it. Confirm in the datasheet that the charger can be set
  for LiFePO4, or pick a LiFePO4 charger, before ordering PCBs. The shared
  KiCad library also has a BQ25071 symbol; settle which part is on the board.
- **Retreat acknowledgement.** The proposal's base station UI shows who
  acknowledged a retreat. Stock Meshtastic gives the sender a delivery ACK
  for each message but nothing the wearer actively confirms. Decide whether
  delivery ACKs are enough and where they're shown (bridge, ATAK), or drop
  this from scope.
- **Latency vs. report interval.** A 30 s report interval plus multi-hop
  delivery can exceed the < 30 s latency target if latency is measured from
  when the firefighter moves. Define latency as report-to-display, or shorten
  the interval and redo the power budget.
- **Man-down detection (stretch).** Stock Meshtastic has no immobility alert,
  so this would break the stock-firmware rule. Leave it out unless it can be
  done on the base station, for example by flagging a node whose position
  hasn't changed for N minutes.

## 9. What the base station needs from the nodes

The CoT bridge (see
[fts_system_plan.md](../base_station/docs/fts_system_plan.md#7-cot-bridge-requirements))
depends on these:

- **Unique owner names** on every node, used as the TAK callsign.
- **Humidity** in environment telemetry, carried into CoT `<detail>` next to
  temperature.
- **Battery voltage** in device telemetry, converted to a LiFePO4 level for
  the marker.
- **Panic alerts:** text messages from the Detection Sensor module named
  `PANIC`, converted to a CoT emergency event.
- **Retreat:** a way for the operator to send the bell message to the mesh.
- **No reports without a fix.** Meshtastic doesn't send positions without a
  fix, but the bridge should still drop 0,0.

## References

- [Meshtastic `seeed_xiao_s3` variant](https://github.com/meshtastic/firmware/tree/master/variants/esp32s3/seeed_xiao_s3)
- [Meshtastic web flasher](https://flasher.meshtastic.org/)
- [Meshtastic configuration reference](https://meshtastic.org/docs/configuration/)
- [Meshtastic LoRa presets](https://meshtastic.org/docs/overview/radio-settings/)
- [Meshtastic Detection Sensor module](https://meshtastic.org/docs/configuration/module/detection-sensor/)
- [Meshtastic External Notification module](https://meshtastic.org/docs/configuration/module/external-notification/)
- [Meshtastic power configuration](https://meshtastic.org/docs/configuration/radio/power/)
- [u-blox MAX-M10S](https://www.u-blox.com/en/product/max-m10-series)
- [Sensirion SHT45](https://sensirion.com/products/catalog/SHT45)
- [TI TPS63020-Q1](https://www.ti.com/product/TPS63020-Q1)
