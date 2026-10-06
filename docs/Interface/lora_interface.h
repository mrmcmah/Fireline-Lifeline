#ifndef LORA_INTERFACE_H
#define LORA_INTERFACE_H

#include <stdint.h>
#include <stdbool.h>
#include "packet.h"

// Ebyte E22-900M22S (SX1262), connected via SPI
#define LORA_SPI_HOST      1
#define LORA_PIN_CS        5
#define LORA_PIN_RST       4
#define LORA_PIN_BUSY       2
#define LORA_PIN_DIO1       3
#define LORA_FREQUENCY_HZ  915000000UL   // 900 MHz ISM band variant

// Initialize the SX1262 radio (SPI bus, reset, frequency, TX power, LoRa params).
// Returns 0 on success, -1 on SPI/radio init failure.
int lora_init(void);

// Transmit a mesh packet. Blocks until transmission completes or times out.
// Returns 0 on success, -1 on failure.
int lora_send(const mesh_packet_t *pkt);

// Non-blocking receive check. Returns true and fills out_pkt if a valid
// packet was received since the last call; returns false otherwise.
bool lora_receive(mesh_packet_t *out_pkt);

// Signal quality of the most recently received packet.
int16_t lora_get_last_rssi(void);
float   lora_get_last_snr(void);

// Relay a packet that isn't addressed to this node (multi-hop mesh behavior).
// Increments hop count, checks TTL, and re-transmits if still valid.
// Returns 0 if relayed, -1 if dropped (max hops exceeded).
int lora_relay(mesh_packet_t *pkt);

#endif // LORA_INTERFACE_H
