#ifndef TEMP_SENSOR_H
#define TEMP_SENSOR_H

#include <stdint.h>
#include <stdbool.h>

// MCP9808, connected via I2C
#define TEMP_SENSOR_I2C_ADDR   0x18   // default MCP9808 address
#define TEMP_SENSOR_SDA_PIN    8      // adjust to actual ESP32-S3 wiring
#define TEMP_SENSOR_SCL_PIN    9

// Initialize I2C bus and configure the MCP9808 (resolution, alert limits if used).
// Returns 0 on success, -1 if the sensor does not ACK on the bus.
int temp_sensor_init(void);

// Read the current temperature in Celsius.
// Returns 0 on success (value written to out_temp_c), -1 on I2C read failure.
int temp_sensor_read(float *out_temp_c);

// Run a repeatability check: take N readings under the same conditions
// and report the spread, used to validate Milestone 1's repeatability goal.
// Returns 0 on success and fills out_min/out_max/out_avg; -1 on failure.
int temp_sensor_repeatability_test(uint8_t num_samples,
                                    float *out_min_c,
                                    float *out_max_c,
                                    float *out_avg_c);

#endif // TEMP_SENSOR_H
