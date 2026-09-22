#ifndef GPS_INTERFACE_H
#define GPS_INTERFACE_H

#include <stdint.h>
#include <stdbool.h>

// u-blox MAX-M10S, connected via UART (NMEA/UBX protocol)
#define GPS_UART_PORT      1
#define GPS_UART_BAUD      9600
#define GPS_UART_RX_PIN    16   // adjust to actual ESP32-S3 wiring
#define GPS_UART_TX_PIN    17

typedef struct {
    float    latitude;      // decimal degrees, valid only if fix_valid
    float    longitude;     // decimal degrees, valid only if fix_valid
    float    hdop;          // horizontal dilution of precision (fix quality)
    uint8_t  num_satellites;
    bool     fix_valid;     // true once module reports a valid 2D/3D fix
    uint32_t last_update_ms;
} gps_fix_t;

// Initialize UART and configure the MAX-M10S (e.g. update rate, NMEA sentences).
// Returns 0 on success, -1 if the module does not respond.
int gps_init(void);

// Poll for new NMEA/UBX data and update the internal fix state.
// Should be called regularly from the main loop or GPS task.
void gps_update(void);

// Get the most recent fix. Returns false if no valid fix has been acquired yet.
bool gps_get_fix(gps_fix_t *out_fix);

// Time since last valid fix, in milliseconds. Useful for staleness checks
// and for falling back to dead-reckoning under canopy per Implementation Issue #2.
uint32_t gps_time_since_fix_ms(void);

#endif // GPS_INTERFACE_H
