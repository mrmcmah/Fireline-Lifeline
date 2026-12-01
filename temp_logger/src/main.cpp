// SHT45 temperature logger: reads the sensor on the J6 header every
// LOG_INTERVAL_S seconds and appends a CSV line to LittleFS in flash.
//
// Log format (/temps.csv):  boot,uptime_s,temp_c,rh_pct,reset_reason
// There is no real-time clock, so each line carries the boot number (counted in
// /boot.txt) and seconds since that boot. The first line logged in each boot
// also carries why the chip last reset (esp_reset_reason(): POWERON, BROWNOUT,
// PANIC, ...); later lines in that boot leave it blank. Logs written by older
// firmware have no reset_reason column. When the log passes MAX_LOG_BYTES it
// moves to /temps_old.csv, replacing the previous one, so flash never fills.
//
// Serial commands (115200 baud): d = dump log, m = measure now, s = status,
// h = help, and the word "clear" followed by Enter to delete the log.

#include <Arduino.h>
#include <LittleFS.h>
#include <Wire.h>
#include <esp_system.h>

// Pins from firmware/variants/esp32s3/wildfire_wearable/variant.h (J6 header)
static const int PIN_SDA = 42;
static const int PIN_SCL = 41;
static const int PIN_LED = 4;            // LED_LORA in variant.h
static const uint32_t BLINK_MS = 1000;    // LED toggles every second

static const uint8_t SHT4X_ADDR = 0x44;
static const uint8_t CMD_MEASURE_HIGH = 0xFD; // T & RH, high repeatability (8.3 ms max)
static const uint8_t CMD_SERIAL_NUMBER = 0x89;
static const uint8_t CMD_SOFT_RESET = 0x94;

static const uint32_t LOG_INTERVAL_S = 30;
static const size_t MAX_LOG_BYTES = 512 * 1024;
static const char *LOG_PATH = "/temps.csv";
static const char *OLD_LOG_PATH = "/temps_old.csv";
static const char *BOOT_PATH = "/boot.txt";
static const char *CSV_HEADER = "boot,uptime_s,temp_c,rh_pct,reset_reason\n";

static uint32_t bootNumber = 0;
static const char *resetReason = "";
static bool resetReasonLogged = false;   // only the boot's first line carries it

static const char *resetReasonName(esp_reset_reason_t r)
{
    switch (r) {
    case ESP_RST_POWERON: return "POWERON";     // power applied
    case ESP_RST_EXT: return "EXT";             // external reset pin
    case ESP_RST_SW: return "SW";               // esp_restart()
    case ESP_RST_PANIC: return "PANIC";         // crash
    case ESP_RST_INT_WDT: return "INT_WDT";     // interrupt watchdog
    case ESP_RST_TASK_WDT: return "TASK_WDT";   // task watchdog
    case ESP_RST_WDT: return "WDT";             // other watchdog
    case ESP_RST_DEEPSLEEP: return "DEEPSLEEP"; // woke from deep sleep
    case ESP_RST_BROWNOUT: return "BROWNOUT";   // supply dipped too low
    case ESP_RST_SDIO: return "SDIO";
    default: return "UNKNOWN";
    }
}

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
    f.printf("%u,%u,%.2f,%.1f,%s\n", (unsigned)bootNumber, (unsigned)uptime, t, rh,
             resetReasonLogged ? "" : resetReason);
    f.close();
    resetReasonLogged = true;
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
    Serial.printf("boot %u, uptime %lus, logging every %us, last reset: %s\n", (unsigned)bootNumber,
                  millis() / 1000, (unsigned)LOG_INTERVAL_S, resetReason);
    Serial.printf("%s: %u bytes, %u readings (rotates at %u bytes)%s\n", LOG_PATH, (unsigned)size,
                  (unsigned)(lines ? lines - 1 : 0), (unsigned)MAX_LOG_BYTES,
                  LittleFS.exists(OLD_LOG_PATH) ? ", plus an older rotated log" : "");
    Serial.printf("flash filesystem: %u of %u bytes used\n", (unsigned)LittleFS.usedBytes(),
                  (unsigned)LittleFS.totalBytes());
}

static void printHelp()
{
    Serial.println("Commands: d = dump log, m = measure now, s = status, h = help,");
    Serial.println("          type clear + Enter = delete the log");
}

static void clearLog()
{
    LittleFS.remove(LOG_PATH);
    LittleFS.remove(OLD_LOG_PATH);
    Serial.println("Log cleared");
}

// Deleting the log takes the whole word "clear" on a line of its own. A single
// letter used to do it, and one stray byte on the UART (noise when the adapter
// powers up, or another program's binary traffic) wiped the log. Any byte other
// than a lowercase letter spoils the line until the next Enter.
static void collectClearWord(int c)
{
    static const char WORD[] = "clear";
    static char line[sizeof(WORD)];
    static size_t len = 0;
    static bool spoiled = false;
    if (c == '\r' || c == '\n') {
        if (!spoiled && len == sizeof(WORD) - 1 && memcmp(line, WORD, len) == 0)
            clearLog();
        len = 0;
        spoiled = false;
    } else if (c < 'a' || c > 'z' || len >= sizeof(WORD) - 1) {
        spoiled = true;
    } else {
        line[len++] = c;
    }
}

static void handleSerial()
{
    while (Serial.available()) {
        int c = Serial.read();
        collectClearWord(c);
        switch (c) {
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
    pinMode(PIN_LED, OUTPUT);
    digitalWrite(PIN_LED, LOW);
    Serial.begin(115200);
    delay(300);
    Serial.println("\n=== SHT45 flash logger ===");

    if (!LittleFS.begin(true)) // formats the partition the first time
        Serial.println("!! LittleFS mount failed; readings will not be saved");
    bootNumber = nextBootNumber();
    resetReason = resetReasonName(esp_reset_reason());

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

    // Drop whatever arrived during boot: it's power-up noise, not a command.
    while (Serial.available())
        Serial.read();
}

void loop()
{
    static uint32_t lastLog = millis();
    static uint32_t lastBlink = millis();
    static bool ledOn = false;
    if (millis() - lastBlink >= BLINK_MS) {
        lastBlink += BLINK_MS;
        ledOn = !ledOn;
        digitalWrite(PIN_LED, ledOn);
    }
    handleSerial();
    if (millis() - lastLog >= LOG_INTERVAL_S * 1000UL) {
        lastLog += LOG_INTERVAL_S * 1000UL;
        logReading(false);
    }
    delay(10);
}
