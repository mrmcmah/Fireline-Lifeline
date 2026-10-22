# ESP32-S3-WROOM-1 (Firmware) pin map — wearable-node-boost-ldo

Every connected pad of U1 in [hardware/wearable-node-boost-ldo](../hardware/wearable-node-boost-ldo/),
with the firmware setting from
[variant.h](../firmware/variants/esp32s3/wildfire_wearable/variant.h).

| Pad | GPIO | Net | Firmware setting |
|---|---|---|---|
| 1 | — | GND | — |
| 2 | — | +3V3 | — |
| 3 | — (EN) | Net-(U1-EN) | — |
| 5 | IO5 | I2C_SDA | `I2C_SDA 5` |
| 6 | IO6 | I2C_SCL | `I2C_SCL 6` |
| 7 | IO7 | GPS_TXO | `GPS_RX_PIN 7` |
| 8 | IO15 | GREEN_LED | `LED_PIN 15` |
| 9 | IO16 | GPS_PPS | `PIN_GPS_PPS 16` |
| 10 | IO17 | GPS_INT | not used |
| 11 | IO18 | GPS_RESET | `PIN_GPS_RESET 18`, `GPS_RESET_MODE LOW` |
| 12 | IO8 | GPS_RXI | `GPS_TX_PIN 8` |
| 13 | IO19 | USB_D− | (USB, built in) |
| 14 | IO20 | USB_D+ | (USB, built in) |
| 15 | IO3 | Net-(U1-IO3) | `EXT_CHRG_DETECT 3`, `EXT_CHRG_DETECT_VALUE LOW` |
| 17 | IO9 | LORA_MOSI | `LORA_MOSI 9` |
| 23 | IO21 | PANIC_BTN | Detection Sensor `monitorPin: 21` (node config) |
| 27 | IO0 | Net-(U1-IO0) | `BUTTON_PIN 0` |
| 31 | IO38 | LORA_RF_SW1 | `SX126X_RXEN 38` |
| 32 | IO39 | LORA_DIO1 | `LORA_DIO1 39` |
| 33 | IO40 | LORA_BUSY | `SX126X_BUSY 40` |
| 34 | IO41 | LORA_NSS | `LORA_CS 41` |
| 35 | IO42 | LORA_RST | `LORA_RESET 42` |
| 36 | IO44 (RXD0) | LORA_SCK | `LORA_SCK 44` |
| 37 | IO43 (TXD0) | LORA_MISO | `LORA_MISO 43` |
| 38 | IO2 | BUZZER_EN | `EXT_NOTIFY_OUT 2` |
| 39 | IO1 | VBAT_SENSE | `BATTERY_PIN 1`, `ADC_MULTIPLIER 2.0` |
| 40 | — | GND | — |
| 41 | — (EPAD) | GND | — |
