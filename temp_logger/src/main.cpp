// SHT45 temperature logger: reads the sensor on the J6 header every
// LOG_INTERVAL_S seconds and appends a CSV line to LittleFS in flash.
//
// Log format (/temps.csv):  boot,uptime_s,temp_c,rh_pct
// There is no real-time clock, so each line carries the boot number (counted in
// /boot.txt) and seconds since that boot. When the log passes MAX_LOG_BYTES it
// moves to /temps_old.csv, replacing the previous one, so flash never fills.
//
// Serial commands (115200 baud): d = dump log, m = measure now, s = status,
// c = clear log, h = help.

#include <Arduino.h>
#include <LittleFS.h>
#include <Wire.h>

// Pins from firmware/variants/esp32s3/wildfire_wearable/variant.h (J6 header)
static const int PIN_SDA = 42;
static const int PIN_SCL = 41;

static const uint8_t SHT4X_ADDR = 0x44;
static const uint8_t CMD_MEASURE_HIGH = 0xFD; // T & RH, high repeatability (8.3 ms max)
static const uint8_t CMD_SERIAL_NUMBER = 0x89;
static const uint8_t CMD_SOFT_RESET = 0x94;

static const uint32_t LOG_INTERVAL_S = 30;
static const size_t MAX_LOG_BYTES = 512 * 1024;
static const char *LOG_PATH = "/temps.csv";
static const char *OLD_LOG_PATH = "/temps_old.csv";
static const char *BOOT_PATH = "/boot.txt";
static const char *CSV_HEADER = "boot,uptime_s,temp_c,rh_pct\n";

static uint32_t bootNumber = 0;

// CRC-8, polynomial 0x31, init 0xFF (SHT4x datasheet section 4.4)
static uint8_t crc8(const uint8_t *data, size_t len)
{
    uint8_t crc = 0xFF;
    for (size_t i = 0; i < len; i++) {
        crc ^= data[i];
        for (int b = 0; b < 8; b++)
            crc = (crc & 0x80) ? (crc << 1) ^ 0x31 : crc << 1;
    }
    return crc;
}

// Send a command, wait, read two CRC-protected 16-bit words.
static bool sht4xCommand(uint8_t cmd, uint16_t waitMs, uint16_t *word0, uint16_t *word1)
{
    Wire.beginTransmission(SHT4X_ADDR);
    Wire.write(cmd);
    if (Wire.endTransmission() != 0)
        return false; // no ACK: sensor missing or bus problem
    delay(waitMs);
    if (Wire.requestFrom(SHT4X_ADDR, (uint8_t)6) != 6)
        return false;
    uint8_t rx[6];
    for (int i = 0; i < 6; i++)
        rx[i] = Wire.read();
    if (crc8(&rx[0], 2) != rx[2] || crc8(&rx[3], 2) != rx[5]) {
        Serial.println("SHT45: CRC mismatch");
        return false;
    }
    *word0 = (rx[0] << 8) | rx[1];
    *word1 = (rx[3] << 8) | rx[4];
    return true;
}

static bool readSht45(float *tempC, float *rhPct)
{
    uint16_t tTicks, rhTicks;
    if (!sht4xCommand(CMD_MEASURE_HIGH, 10, &tTicks, &rhTicks))
        return false;
    *tempC = -45.0f + 175.0f * tTicks / 65535.0f;
    *rhPct = constrain(-6.0f + 125.0f * rhTicks / 65535.0f, 0.0f, 100.0f);
    return true;
}

static void rotateLogIfFull()
{
    File f = LittleFS.open(LOG_PATH, "r");
    size_t size = f ? f.size() : 0;
    f.close();
    if (size < MAX_LOG_BYTES)
        return;
    LittleFS.remove(OLD_LOG_PATH);
    LittleFS.rename(LOG_PATH, OLD_LOG_PATH);
    Serial.printf("Log reached %u bytes; moved to %s\n", (unsigned)size, OLD_LOG_PATH);
}

static void logReading(bool printOnly)
{
    float t, rh;
    if (!readSht45(&t, &rh)) {
        Serial.println("SHT45: no reading (check the sensor on J6, address 0x44)");
        return;
    }
    uint32_t uptime = millis() / 1000;
    Serial.printf("boot %u  t+%us  %.2f C  %.1f %%RH%s\n", (unsigned)bootNumber, (unsigned)uptime, t, rh,
                  printOnly ? "  (not logged)" : "");
    if (printOnly)
        return;

    rotateLogIfFull();
    bool isNew = !LittleFS.exists(LOG_PATH);
    File f = LittleFS.open(LOG_PATH, "a");
    if (!f) {
        Serial.println("!! could not open log for writing");
        return;
    }
    if (isNew)
        f.print(CSV_HEADER);
    f.printf("%u,%u,%.2f,%.1f\n", (unsigned)bootNumber, (unsigned)uptime, t, rh);
    f.close();
}

static void dumpFile(const char *path)
{
    File f = LittleFS.open(path, "r");
    if (!f)
        return;
    Serial.printf("=== BEGIN %s ===\n", path);
    while (f.available())
        Serial.write(f.read());
    Serial.printf("=== END %s ===\n", path);
    f.close();
}

static void printStatus()
{
    File f = LittleFS.open(LOG_PATH, "r");
    size_t size = f ? f.size() : 0;
    size_t lines = 0;
    while (f && f.available())
        if (f.read() == '\n')
            lines++;
    f.close();
    Serial.printf("boot %u, uptime %lus, logging every %us\n", (unsigned)bootNumber, millis() / 1000,
                  (unsigned)LOG_INTERVAL_S);
    Serial.printf("%s: %u bytes, %u readings (rotates at %u bytes)%s\n", LOG_PATH, (unsigned)size,
                  (unsigned)(lines ? lines - 1 : 0), (unsigned)MAX_LOG_BYTES,
                  LittleFS.exists(OLD_LOG_PATH) ? ", plus an older rotated log" : "");
    Serial.printf("flash filesystem: %u of %u bytes used\n", (unsigned)LittleFS.usedBytes(),
                  (unsigned)LittleFS.totalBytes());
}

static void printHelp()
{
    Serial.println("Commands: d = dump log, m = measure now, s = status, c = clear log, h = help");
}

static void handleSerial()
{
    while (Serial.available()) {
        switch (Serial.read()) {
        case 'd':
            dumpFile(OLD_LOG_PATH);
            dumpFile(LOG_PATH);
            break;
        case 'm':
            logReading(true);
            break;
        case 's':
            printStatus();
            break;
        case 'c':
            LittleFS.remove(LOG_PATH);
            LittleFS.remove(OLD_LOG_PATH);
            Serial.println("Log cleared");
            break;
        case 'h':
            printHelp();
            break;
        }
    }
}

static uint32_t nextBootNumber()
{
    uint32_t n = 0;
    File f = LittleFS.open(BOOT_PATH, "r");
    if (f) {
        n = f.parseInt();
        f.close();
    }
    // Write a temp file and rename it over the old one: a reset mid-write must
    // not leave the counter empty (it would restart at 1 and repeat boot numbers).
    f = LittleFS.open("/boot.tmp", "w");
    if (f) {
        f.print(n + 1);
        f.close();
        LittleFS.rename("/boot.tmp", BOOT_PATH);
    }
    return n + 1;
}

void setup()
{
    Serial.begin(115200);
    delay(300);
    Serial.println("\n=== SHT45 flash logger ===");

    if (!LittleFS.begin(true)) // formats the partition the first time
        Serial.println("!! LittleFS mount failed; readings will not be saved");
    bootNumber = nextBootNumber();

    Wire.begin(PIN_SDA, PIN_SCL, 100000);
    Wire.beginTransmission(SHT4X_ADDR);
    Wire.write(CMD_SOFT_RESET);
    Wire.endTransmission();
    delay(2);

    uint16_t sn0, sn1;
    if (sht4xCommand(CMD_SERIAL_NUMBER, 2, &sn0, &sn1))
        Serial.printf("SHT45 found at 0x44, serial %04X%04X\n", sn0, sn1);
    else
        Serial.println("!! SHT45 not answering at 0x44 (SDA=GPIO42, SCL=GPIO41)");

    printStatus();
    printHelp();
    logReading(false);
}

void loop()
{
    static uint32_t lastLog = millis();
    handleSerial();
    if (millis() - lastLog >= LOG_INTERVAL_S * 1000UL) {
        lastLog += LOG_INTERVAL_S * 1000UL;
        logReading(false);
    }
    delay(10);
}
