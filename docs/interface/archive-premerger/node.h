/**
 * node.h
 * Top-level interface for a wearable mesh node. Ties together GPS,
 * LoRa, temperature sensor, panic button, and power management into
 * one node identity and one periodic report sent over the mesh.
 */

#ifndef NODE_H
#define NODE_H

#include <stdint.h>
#include <stdbool.h>
#include "gps_module.h"
#include "lora_module.h"
#include "temperature_sensor.h"
#include "panic_button.h"
#include "power_management.h"

#define NODE_ID_LEN   4   /* unique ID assigned per physical node */

/* One periodic report: everything this node shares with the mesh. */
typedef struct {
    uint8_t       node_id[NODE_ID_LEN];
    gps_fix_t     position;
    float         temperature_c;
    panic_event_t alert;
    uint8_t       battery_percent;
    uint8_t       hop_count;      /* incremented as it's relayed */
} node_report_t;

/* Initializes all subsystems (GPS, LoRa, temp sensor, panic button,
 * power management) and assigns the node's ID. */
bool node_init(const uint8_t node_id[NODE_ID_LEN], battery_chemistry_t chemistry);

/* Non-blocking; call from the main loop. Polls all sensors/inputs and
 * fills *out_report with the latest values. Returns true if the report
 * changed enough to be worth sending (new fix, new alert, etc.). */
bool node_update(node_report_t *out_report);

/* Sends a report over the mesh (wraps lora_send with packet framing). */
bool node_send_report(const node_report_t *report);

/* Relays a report received from another node (increments hop_count). */
bool node_relay_report(node_report_t *report);

/* Puts idle subsystems to sleep between report intervals to conserve
 * battery, per the 16-hour runtime requirement. */
void node_enter_low_power_mode(void);
void node_exit_low_power_mode(void);

#endif /* NODE_H */
