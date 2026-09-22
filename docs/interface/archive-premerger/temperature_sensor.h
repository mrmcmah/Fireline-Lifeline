#ifndef TEMPERATURE_SENSOR_H
#define TEMPERATURE_SENSOR_H

#include <stdint.h>
#include <stdbool.h>

/* Measurement resolution vs. conversion time tradeoff. */
typedef enum {
    TEMP_RES_0_5000_C  = 0,  /* ~30ms */
    TEMP_RES_0_2500_C  = 1,  /* ~65ms */
    TEMP_RES_0_1250_C  = 2,  /* ~130ms */
    TEMP_RES_0_0625_C  = 3   /* ~250ms (default) */
} temp_resolution_t;

/* Initializes I2C and verifies the sensor's device ID. */
bool temp_sensor_init(void);

/* Sets measurement resolution. */
bool temp_sensor_set_resolution(temp_resolution_t resolution);

/* read of current ambient temperature in Celsius. */
bool temp_sensor_read_celsius(float *out_temp_c);

/* Configures onboard high/low alert thresholds (for a future low-power
 * mode where the MCU sleeps until an out-of-range event wakes it). */
bool temp_sensor_set_alert_thresholds(float low_c, float high_c);

/* Shutdown (~0.1uA) / wake, used between reporting intervals. */
bool temp_sensor_enter_shutdown(void);
bool temp_sensor_wake(void);

#endif 
