"""
test_packets.py

Packet simulator


"""
import random
import time
from datetime import datetime
from bridge.meshtastic_client import parse_packet
from bridge import database, cot


def generate_telemetry_packet(node_id="!2b4c8f2a"):
    packet = {  
        "fromId": node_id,
        "decoded": {
            "portnum": "TELEMETRY_APP",
            "telemetry": {
                "deviceMetrics": {
                    "batteryLevel": random.randint(50,100),
                    "voltage": round(random.uniform(3.7,4.2),2)
                },
                "environmentMetrics":{
                    "temperature": round(random.uniform(12.0, 25.0),1),
                    "relativeHumidity": round(random.uniform(30.0, 80.0),1)
                }
            }
        }
    }
    
    return packet

def generate_position_packet(node_id="!2b4c8f2a", lat=42.2808, lon=-83.7430):
    # Small random offset so the marker moves around on the TAK map
    lat = round(lat + random.uniform(-0.0005, 0.0005), 6)
    lon = round(lon + random.uniform(-0.0005, 0.0005), 6)
    packet = {
        "fromId": node_id,
        "decoded": {
            "portnum": "POSITION_APP",
            "position": {
                "latitude": lat,
                "longitude": lon,
                "altitude": random.randint(250, 270)
            }
        }
    }
    return packet


def test_parse():
    # Packets should parse into the expected node info
    pos = parse_packet(generate_position_packet())
    assert pos["packet_type"] == "POSITION_APP"
    assert pos["latitude"] is not None and pos["longitude"] is not None
    tel = parse_packet(generate_telemetry_packet())
    assert tel["packet_type"] == "TELEMETRY_APP"
    assert "batteryLevel" in tel["device_metrics"]
    print("parse OK")


def send_simulated(node_id="!a1b2c3d4", count=5, delay=2):
    # Same path as main.py: parse -> database -> CoT -> TAK server
    from bridge.tak_client import update_tak
    for _ in range(count):
        for packet in (generate_position_packet(node_id), generate_telemetry_packet(node_id)):
            node_info = parse_packet(packet)
            if node_info is not None and database.update_node(node_id, node_info):
                cot_event = cot.create_cot_event(database.get_node(node_id))
                if cot_event is not None:
                    print(datetime.now().strftime("%H:%M:%S"), "sending", cot_event.decode())
                    update_tak(cot_event)
        time.sleep(delay)


if __name__ == "__main__":
    test_parse()
    send_simulated(count=150, delay=2)
    time.sleep(1)  # let the last event flush before exiting