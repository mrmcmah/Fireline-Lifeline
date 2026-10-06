#ifndef TEMP_HUM_SENSOR_H
#define TEMP_HUM_SENSOR_H

#include <stdint.h>
#include <stdbool.h>

// Sensirion SHT45, connected via I2C (temperature + humidity in one part)
#define SENSOR_I2C_ADDR        0x44   // SHT45 default address
#define SENSOR_SDA_PIN         8      // adjust to actual ESP32-S3 wiring
#define SENSOR_SCL_PIN         9

// Initialize I2C bus and verify the SHT45 responds.
// Returns 0 on success, -1 if the sensor does not ACK on the bus.
int temp_hum_sensor_init(void);

// Read temperature (Celsius) and relative humidity (0-100 %) from a single
// measurement so the two values are consistent. Either pointer may be NULL.
// Returns 0 on success, -1 on I2C/CRC failure.
int temp_hum_sensor_read(float *out_temp_c, float *out_humidity_pct);

// Convenience wrappers around temp_hum_sensor_read().
int temp_sensor_read(float *out_temp_c);
int humidity_sensor_read(float *out_humidity_percent);

// Run a repeatability check: take N readings under the same conditions
// and report the spread, used to validate Milestone 1's repeatability goal.
// Returns 0 on success and fills out_min/out_max/out_avg; -1 on failure.
int temp_sensor_repeatability_test(uint8_t num_samples,
                                   float *out_min_c,
                                   float *out_max_c,
                                   float *out_avg_c);

#endif // TEMP_HUM_SENSOR_H