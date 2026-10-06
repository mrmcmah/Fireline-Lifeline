#ifndef NODE_IO_H
#define NODE_IO_H

#include <stdint.h>
#include <stdbool.h>

// Panic button, alert buzzer, status LEDs and battery sense for the wearable node.
// TODO: confirm all pins against the final PCB.
#define PANIC_BUTTON_PIN   10    // momentary, active-low with pull-up
#define BUZZER_PIN         11    // active piezo, drive high = on
#define LED_MESH_PIN       12
#define LED_BATT_HIGH_PIN  13
#define LED_BATT_MID_PIN   14
#define LED_BATT_LOW_PIN   15
#define BATTERY_ADC_PIN    7     // via divider from the LiFePO4 cell

typedef enum {
    LED_MESH,
    LED_BATT_HIGH,
    LED_BATT_MID,
    LED_BATT_LOW
} led_id_t;

typedef enum {
    BUZZER_PATTERN_OFF,
    BUZZER_PATTERN_ACK,       // short chirp: panic sent / acknowledged
    BUZZER_PATTERN_RETREAT    // continuous/fast beeping: emergency retreat
} buzzer_pattern_t;

// Configure GPIO, ADC and button debounce. Returns 0 on success, -1 on failure.
int node_io_init(void);

// Debounced panic button: returns true once per press (event is consumed).
bool panic_button_pressed(void);

// Start a buzzer pattern. Non-blocking; node_io_update() advances the pattern.
void buzzer_play(buzzer_pattern_t pattern);

void led_set(led_id_t led, bool on);

// Battery voltage in millivolts, and a coarse 0-100 % estimate.
// LiFePO4 has a very flat discharge curve, so the percentage is only reliable
// as a 3-tier indicator (matches the 3 battery LEDs).
uint16_t battery_mv(void);
uint8_t  battery_percent(void);

// Call regularly from the main loop: debounce, buzzer patterns, battery LEDs.
void node_io_update(void);

#endif // NODE_IO_H