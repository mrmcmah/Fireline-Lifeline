"""
meshtastic_client.py

Receives and parses Meshtastic packets

References
- Meshtastic Python API:
  https://python.meshtastic.org/
- TCP interface source
  https://github.com/meshtastic/python/blob/master/meshtastic/tcp_interface.py
- PyPubSub documentation
  https://pypubsub.readthedocs.io/en/stable/
"""
import meshtastic.tcp_interface
from pubsub import pub

def on_receive(packet, interface): # called when packet arrives
    print(f"Received: {packet}")
    node_info = parse_packet(packet)

def parse_packet(packet):
    decoded = packet.get("decoded", {})
    node = packet.get("fromId")
    packet_type = decoded.get("portnum")
    if packet_type == "POSITION_APP":
        # Extract GPS coordinates
        pos = decoded.get("position", {})
        parsed = {
            "node": node,
            "packet_type": packet_type,
            "latitude": pos.get("latitude"),
            "longitude": pos.get("longitude"),
            "altitude": pos.get("altitude")
        }
    elif packet_type == "TELEMETRY_APP":
        # Extract telemetry information
        tel = decoded.get("telemetry", {})
        device = tel.get("deviceMetrics", {})
        sensor = tel.get("environmentMetrics", {})
        parsed = {
          "node": node,
          "packet_type": packet_type,
          "device_metrics": device,
          "sensor_metrics": sensor
        }
    else:
        # Not handling other packet types
        return None
    return parsed


if __name__ == "__main__":
  pub.subscribe(on_receive, "meshtastic.receive")

  interface = meshtastic.tcp_interface.TCPInterface(hostname="local_host")

  input("Listening for packets")
  interface.close()