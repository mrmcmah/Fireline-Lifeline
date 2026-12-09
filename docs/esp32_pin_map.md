# ESP32-S3-WROOM-1 (Firmware) pin map — wearable-node-boost-ldo-v2

Every pad of U1 in [hardware/wearable-node-boost-ldo-v2](../hardware/wearable-node-boost-ldo-v2/)
(Processor.kicad_sch), with the firmware setting from
[variant.h](../firmware/variants/esp32s3/wildfire_wearable/variant.h).

| Pad | GPIO | Net | Firmware setting |
|---|---|---|---|
| 1 | — | GND | — |
| 2 | — | +3V3 | — |
| 3 | — (EN) | Net-(U1-EN) | — |
| 4 | IO4 | GREEN_LED | `LED_PIN 4` |
| 5 | IO5 | GPS_RESET | `PIN_GPS_RESET 5`, `GPS_RESET_MODE LOW` |
| 6 | IO6 | GPS_INT | not used |
| 7 | IO7 | GPS_PPS | `PIN_GPS_PPS 7` |
| 8 | IO15 | GPS_RXI | `GPS_TX_PIN 15` |
| 9 | IO16 | GPS_TXO | `GPS_RX_PIN 16` |
| 10 | IO17 | CHG_FAULT (BQ25171 STAT1) | not used |
| 11 | IO18 | — | not connected |
| 12 | IO8 | VBAT_SENSE | `BATTERY_PIN 8`, `ADC_MULTIPLIER 2.0` |
| 13 | IO19 | USB_D− | (USB, built in) |
| 14 | IO20 | USB_D+ | (USB, built in) |
| 15 | IO3 | — | not connected |
| 16 | IO46 | — | not connected |
| 17 | IO9 | CHG_STAT (BQ25171 STAT2, via R2) | `EXT_CHRG_DETECT 9`, `EXT_CHRG_DETECT_VALUE LOW` |
| 18 | IO10 | LORA_NSS | `LORA_CS 10` |
| 19 | IO11 | LORA_MOSI | `LORA_MOSI 11` |
| 20 | IO12 | LORA_SCK | `LORA_SCK 12` |
| 21 | IO13 | LORA_MISO | `LORA_MISO 13` |
| 22 | IO14 | LORA_RST | `LORA_RESET 14` |
| 23 | IO21 | LORA_DIO1 | `LORA_DIO1 21` |
| 24 | IO47 | LORA_RF_SW1 | `SX126X_RXEN 47` |
| 25 | IO48 | LORA_BUSY | `SX126X_BUSY 48` |
| 26 | IO45 | — | not connected |
| 27 | IO0 | BOOT (SW2) | `BUTTON_PIN 0` |
| 28–30 | IO35–37 | — | not connected |
| 31–33 | IO38–40 | J8 debug header | not used |
| 34 | IO41 | I2C_SCL | `I2C_SCL 41` |
| 35 | IO42 | I2C_SDA | `I2C_SDA 42` |
| 36 | IO44 (RXD0) | UART0_RX (J8) | `UART_RX 44` |
| 37 | IO43 (TXD0) | UART0_TX (J8) | `UART_TX 43` |
| 38 | IO2 | BUZZER_EN | `EXT_NOTIFY_OUT 2` |
| 39 | IO1 | PANIC_BTN | `DETECTION_SENSOR_PIN 1` (Detection Sensor default) |
| 40, 41 | — | GND | — |
