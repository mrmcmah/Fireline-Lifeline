// Bare SX1262 SPI test for the wearable board.
//
// Every few seconds it:
//   1. Checks each radio pin's idle level (is MISO driven or floating?).
//   2. Resets the SX1262 and times how long BUSY takes to go low.
//   3. Sends GetStatus, reads the version string (should start "SX1261"),
//      reads the sync-word register (reset value 0x14 0x24), then writes and
//      reads back a register to prove MOSI and MISO both work.
// Everything is printed on UART0 at 115200 baud. SPI runs at 500 kHz so a
// logic analyzer at 24 MHz sees ~48 samples per clock.

#include <Arduino.h>
#include <SPI.h>

// Same pins as firmware/variants/esp32s3/wildfire_wearable/variant.h
static const int PIN_SCK = 12;
static const int PIN_MISO = 13;
static const int PIN_MOSI = 11;
static const int PIN_NSS = 10;
static const int PIN_RST = 14;
static const int PIN_BUSY = 48;
static const int PIN_DIO1 = 21;
static const int PIN_RXEN = 47; // RF_SW1

static const uint32_t SPI_HZ = 500000;
static SPIClass radioSpi(FSPI);
static const SPISettings spiSettings(SPI_HZ, MSBFIRST, SPI_MODE0);

// SX126x opcodes and registers (Semtech DS_SX1261-2 section 13)
static const uint8_t CMD_GET_STATUS = 0xC0;
static const uint8_t CMD_READ_REGISTER = 0x1D;
static const uint8_t CMD_WRITE_REGISTER = 0x0D;
static const uint8_t CMD_SET_STANDBY = 0x80;
static const uint16_t REG_VERSION_STRING = 0x0320;
static const uint16_t REG_SYNC_WORD = 0x0740;

static void printHex(const uint8_t *buf, size_t n)
{
    for (size_t i = 0; i < n; i++)
        Serial.printf("%02X ", buf[i]);
}

static bool waitBusyLow(uint32_t timeoutMs, uint32_t *tookUs = nullptr)
{
    uint32_t start = micros();
    while (digitalRead(PIN_BUSY)) {
        if (micros() - start > timeoutMs * 1000) {
            if (tookUs)
                *tookUs = micros() - start;
            return false;
        }
    }
    if (tookUs)
        *tookUs = micros() - start;
    return true;
}

// One NSS-framed transaction: send tx[], capture what came back in rx[].
static bool transfer(const uint8_t *tx, uint8_t *rx, size_t n)
{
    if (!waitBusyLow(100)) {
        Serial.println("  !! BUSY still high before transfer (100 ms timeout)");
        return false;
    }
    radioSpi.beginTransaction(spiSettings);
    digitalWrite(PIN_NSS, LOW);
    for (size_t i = 0; i < n; i++)
        rx[i] = radioSpi.transfer(tx[i]);
    digitalWrite(PIN_NSS, HIGH);
    radioSpi.endTransaction();
    return true;
}

static void decodeStatus(uint8_t s)
{
    static const char *modes[] = {"?0", "?1", "STBY_RC", "STBY_XOSC", "FS", "RX", "TX", "?7"};
    static const char *cmds[] = {"?0", "?1", "data available", "cmd timeout", "cmd processing error",
                                 "failure to execute", "TX done", "?7"};
    Serial.printf("0x%02X -> mode=%s, cmd=%s", s, modes[(s >> 4) & 7], cmds[(s >> 1) & 7]);
    if (s == 0xFF || s == 0x00)
        Serial.print("   (all ones/zeros: nothing is answering on MISO)");
    Serial.println();
}

// Idle level of a pin with the ESP32's own pull-down, then pull-up.
// Reads 1 with pull-down => something is actively driving it high.
static void probePin(const char *name, int pin)
{
    pinMode(pin, INPUT_PULLDOWN);
    delayMicroseconds(200);
    int withDown = digitalRead(pin);
    pinMode(pin, INPUT_PULLUP);
    delayMicroseconds(200);
    int withUp = digitalRead(pin);
    pinMode(pin, INPUT);
    const char *verdict = (withDown && withUp)    ? "DRIVEN HIGH"
                          : (!withDown && !withUp) ? "DRIVEN LOW"
                          : (!withDown && withUp)  ? "floating (follows the pull)"
                                                   : "odd (high with pull-down, low with pull-up)";
    Serial.printf("  %-5s GPIO%-2d  pull-down:%d  pull-up:%d  -> %s\n", name, pin, withDown, withUp, verdict);
}

static void pinCheck()
{
    Serial.println("[1] Pin check, radio held in reset (its MISO should float):");
    digitalWrite(PIN_RST, LOW);
    delay(2);
    probePin("MISO", PIN_MISO);
    probePin("BUSY", PIN_BUSY);
    probePin("DIO1", PIN_DIO1);

    Serial.println("    Radio out of reset, NSS high (not selected, MISO should still float):");
    digitalWrite(PIN_RST, HIGH);
    delay(10);
    probePin("MISO", PIN_MISO);
    probePin("BUSY", PIN_BUSY);

    Serial.println("    Radio selected (NSS low, no clocks; SX1262 should drive MISO):");
    digitalWrite(PIN_NSS, LOW);
    delayMicroseconds(50);
    probePin("MISO", PIN_MISO);
    digitalWrite(PIN_NSS, HIGH);

    // NSS drive check: the line has a 10k pull-up and a 47R to the radio.
    pinMode(PIN_NSS, OUTPUT);
    digitalWrite(PIN_NSS, HIGH);
    Serial.println("    NSS driven HIGH now; measure J7 pin 4 with a meter (should be 3.3 V).");

    // Give the SPI peripheral its pins back after the probing.
    radioSpi.end();
    radioSpi.begin(PIN_SCK, PIN_MISO, PIN_MOSI, -1);
}

static void resetRadio()
{
    Serial.println("[2] Reset: RST low 1 ms, then wait for BUSY low");
    digitalWrite(PIN_RST, LOW);
    delay(1);
    digitalWrite(PIN_RST, HIGH);
    uint32_t took;
    if (waitBusyLow(50, &took))
        Serial.printf("  BUSY went low after %lu us (normal: a few ms)\n", (unsigned long)took);
    else
        Serial.println("  !! BUSY never went low within 50 ms");
}

static void spiTests()
{
    uint8_t tx[24], rx[24];

    Serial.println("[3] GetStatus (C0 00):");
    tx[0] = CMD_GET_STATUS;
    tx[1] = 0x00;
    if (transfer(tx, rx, 2)) {
        Serial.print("  MISO: ");
        printHex(rx, 2);
        Serial.print("\n  status ");
        decodeStatus(rx[1]);
    }

    Serial.println("[4] SetStandby(STDBY_RC) (80 00):");
    tx[0] = CMD_SET_STANDBY;
    tx[1] = 0x00;
    if (transfer(tx, rx, 2)) {
        Serial.print("  MISO: ");
        printHex(rx, 2);
        Serial.println();
    }

    Serial.println("[5] ReadRegister 0x0320 version string (1D 03 20 00 + 16 bytes):");
    memset(tx, 0, sizeof(tx));
    tx[0] = CMD_READ_REGISTER;
    tx[1] = REG_VERSION_STRING >> 8;
    tx[2] = REG_VERSION_STRING & 0xFF;
    if (transfer(tx, rx, 4 + 16)) {
        Serial.print("  MISO: ");
        printHex(rx, 20);
        Serial.print("\n  text: \"");
        for (int i = 4; i < 20; i++)
            Serial.print(isprint(rx[i]) ? (char)rx[i] : '.');
        Serial.println("\"");
        Serial.println(memcmp(&rx[4], "SX1261", 6) == 0 ? "  OK: SX126x found"
                                                        : "  !! expected text starting with SX1261");
    }

    Serial.println("[6] ReadRegister 0x0740 sync word (reset value 14 24):");
    memset(tx, 0, sizeof(tx));
    tx[0] = CMD_READ_REGISTER;
    tx[1] = REG_SYNC_WORD >> 8;
    tx[2] = REG_SYNC_WORD & 0xFF;
    if (transfer(tx, rx, 4 + 2)) {
        Serial.print("  MISO: ");
        printHex(rx, 6);
        Serial.printf("\n  sync word = %02X %02X\n", rx[4], rx[5]);
    }

    Serial.println("[7] Write sync word A5 5A, read it back (tests MOSI -> chip -> MISO):");
    tx[0] = CMD_WRITE_REGISTER;
    tx[1] = REG_SYNC_WORD >> 8;
    tx[2] = REG_SYNC_WORD & 0xFF;
    tx[3] = 0xA5;
    tx[4] = 0x5A;
    transfer(tx, rx, 5);
    memset(tx, 0, sizeof(tx));
    tx[0] = CMD_READ_REGISTER;
    tx[1] = REG_SYNC_WORD >> 8;
    tx[2] = REG_SYNC_WORD & 0xFF;
    if (transfer(tx, rx, 4 + 2)) {
        Serial.printf("  read back %02X %02X -> %s\n", rx[4], rx[5],
                      (rx[4] == 0xA5 && rx[5] == 0x5A) ? "OK, SPI works both ways" : "!! mismatch");
    }
}

void setup()
{
    Serial.begin(115200);
    delay(500);
    Serial.println("\n\n=== Wearable SX1262 SPI test ===");
    Serial.printf("SCK=%d MISO=%d MOSI=%d NSS=%d RST=%d BUSY=%d DIO1=%d RXEN=%d, SPI %lu Hz mode 0\n", PIN_SCK,
                  PIN_MISO, PIN_MOSI, PIN_NSS, PIN_RST, PIN_BUSY, PIN_DIO1, PIN_RXEN, (unsigned long)SPI_HZ);

    pinMode(PIN_NSS, OUTPUT);
    digitalWrite(PIN_NSS, HIGH);
    pinMode(PIN_RST, OUTPUT);
    digitalWrite(PIN_RST, HIGH);
    pinMode(PIN_RXEN, OUTPUT);
    digitalWrite(PIN_RXEN, LOW); // antenna switch off; not needed for SPI
    pinMode(PIN_BUSY, INPUT);
    pinMode(PIN_DIO1, INPUT);
    radioSpi.begin(PIN_SCK, PIN_MISO, PIN_MOSI, -1); // NSS is driven by hand
}

void loop()
{
    static uint32_t pass = 0;
    Serial.printf("\n---------- pass %lu ----------\n", (unsigned long)++pass);
    pinCheck();
    resetRadio();
    spiTests();
    delay(3000);
}
