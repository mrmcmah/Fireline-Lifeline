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


def parse_packet(packet):
    decoded = packet.get("decoded", {})
    node = packet.get("fromId")
    packet_type = decoded.get("portnum")
    if packet_type == "POSITION_APP":
        # Extract GPS coordinates
        pos = decoded.get("position", {})
        lat = pos.get("latitude")
        lon = pos.get("longitude")
        # Fall back to integer degrees * 1e7 if float fields are missing
        if lat is None and pos.get("latitudeI") is not None:
            lat = pos["latitudeI"] / 1e7
        if lon is None and pos.get("longitudeI") is not None:
            lon = pos["longitudeI"] / 1e7
        parsed = {
            "node": node,
            "packet_type": packet_type,
            "latitude": lat,
            "longitude": lon,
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


def start_meshtastic(callback):
  def on_receive(packet, interface): # Called when packet arrives
    node_info = parse_packet(packet)

    if node_info is not None:
      callback(node_info)

  pub.subscribe(on_receive, "meshtastic.receive")

  interface = meshtastic.tcp_interface.TCPInterface(hostname="localhost")

  # Caller (main.py) keeps the program alive and closes the interface
  return interface