"""
cot.py

Converts firefighter node data into CoT events

References
- [PyTAK Documentation](https://pytak.readthedocs.io/en/latest/)
- [PyTAK Examples](https://pytak.readthedocs.io/en/latest/examples/)
- [PyTAK GitHub](https://github.com/snstac/pytak)
- [Python XML ElementTree](https://docs.python.org/3/library/xml.etree.elementtree.html)
"""

import asyncio
import pytak
import xml.etree.ElementTree as ET

# How long a position stays valid on the TAK map before going stale
STALE_SECONDS = 300


def create_cot_event(node):
    """Generate node COT event

    Takes the combined node state from database.py and returns CoT XML
    as bytes, ready to send. Returns None if the node has no position yet,
    since a CoT event needs a point.
    """
    lat = node.get("latitude")
    lon = node.get("longitude")
    if lat is None or lon is None:
        return None

    node_id = node.get("node")
    now = pytak.cot_time()

    root = ET.Element("event")
    root.set("version", "2.0")
    root.set("uid", str(node_id))
    root.set("type", "a-f-G-U-C")   # friendly ground unit
    root.set("how", "m-g")          # machine, GPS derived
    root.set("time", now)
    root.set("start", now)
    root.set("stale", pytak.cot_time(STALE_SECONDS))

    point = ET.SubElement(root, "point")
    point.set("lat", str(lat))
    point.set("lon", str(lon))
    point.set("hae", str(node.get("altitude") or 0))
    point.set("ce", "9999999")      # accuracy unknown
    point.set("le", "9999999")

    detail = ET.SubElement(root, "detail")
    contact = ET.SubElement(detail, "contact")
    contact.set("callsign", str(node_id))

    device = node.get("device_metrics") or {}
    sensor = node.get("sensor_metrics") or {}

    if device.get("batteryLevel") is not None:
        status = ET.SubElement(detail, "status")
        status.set("battery", str(device["batteryLevel"]))

    # Telemetry goes in remarks so it shows up in the TAK contact details
    parts = []
    if device.get("batteryLevel") is not None:
        parts.append(f"Battery: {device['batteryLevel']}%")
    if device.get("voltage") is not None:
        parts.append(f"Voltage: {device['voltage']}V")
    if sensor.get("temperature") is not None:
        parts.append(f"Temp: {sensor['temperature']}C")
    if sensor.get("relativeHumidity") is not None:
        parts.append(f"Humidity: {sensor['relativeHumidity']}%")
    if parts:
        remarks = ET.SubElement(detail, "remarks")
        remarks.text = ", ".join(parts)

    return ET.tostring(root, encoding="utf-8", xml_declaration=False)


def create_position_event():
    pass