#ifndef PACKET_H
#define PACKET_H

#include <stdint.h>

// Packet types exchanged over the LoRa mesh
typedef enum {
    PACKET_TYPE_TELEMETRY = 0x01,  // node position + temperature
    PACKET_TYPE_RELAY     = 0x02,  // forwarded telemetry from another node
    PACKET_TYPE_PANIC     = 0x03,  // panic button / man-down alert
    PACKET_TYPE_ACK       = 0x04   // link-layer acknowledgment
} packet_type_t;

// Core telemetry payload: node ID, GPS coordinates, temperature
typedef struct __attribute__((packed)) {
    uint8_t  node_id;         // unique ID assigned to each wearable node
    float    latitude;        // decimal degrees
    float    longitude;       // decimal degrees
    float    temperature_c;   // ambient/body temperature reading
    uint32_t timestamp_ms;    // millis() at time of GPS/temp read
} telemetry_payload_t;

// Full mesh packet: header + payload + routing metadata
typedef struct __attribute__((packed)) {
    packet_type_t type;
    uint8_t  origin_node_id;   // node that generated the reading
    uint8_t  hop_count;        // number of relays this packet has passed through
    uint8_t  max_hops;         // TTL to prevent infinite relay loops
    telemetry_payload_t payload;
} mesh_packet_t;

// Serialize a mesh_packet_t into a byte buffer for LoRa transmission.
// Returns number of bytes written, or -1 on error (buffer too small).
int packet_serialize(const mesh_packet_t *pkt, uint8_t *buf, uint16_t buf_len);

// Deserialize a byte buffer received over LoRa into a mesh_packet_t.
// Returns 0 on success, -1 on malformed/too-short packet.
int packet_deserialize(const uint8_t *buf, uint16_t buf_len, mesh_packet_t *out_pkt);

// Increment hop_count and check against max_hops before relaying.
// Returns 1 if the packet should still be relayed, 0 if it has expired.
int packet_should_relay(mesh_packet_t *pkt);

#endif // PACKET_H
