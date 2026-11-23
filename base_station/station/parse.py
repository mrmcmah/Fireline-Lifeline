"""
Turn nested dicts into one flat app

"""

import time

def handle(packet, my_num=None):
    num = packet.get("from") # sender node number

    if num is None or num == my_num:
       # skip base's own packets
        return None

    d = packet.get("decoded", {})
    port = d.get("portnum")
    hop_start = packet.get("hopStart")

    ev = {
        "node": f"!{num:08x}",
        "id": packet.get("id"),
        "received_at": time.time(),
        "snr": packet.get("rxSnr"),
        "rssi": packet.get("rxRssi"),
        "hops": hop_start - packet.get("hopLimit", 0) if hop_start is not None else None,
        "source": "real",
    }

    if port == "POSITION_APP":
        p = d.get("position", {})
        if "latitude" not in p: # position packet w/o GPS fix
            return None
        ev |= {"kind": "position", "lat": p["latitude"], "lon": p["longitude"],
               "sats": p.get("satsInView"), "sent_at": p.get("time")}
    elif port == "TELEMETRY_APP":
        t = d.get("telemetry", {})
        if "environmentMetrics" in t:
            ev |= {"kind": "environment", "temp_c": t["environmentMetrics"].get("temperature"),
                   "humidity": t["environmentMetrics"].get("relativeHumidity"),"sent_at": t.get("time")}
        elif "deviceMetrics" in t:
            ev |= {"kind": "device", "voltage": t["deviceMetrics"].get("voltage"),
                   "battery": t["deviceMetrics"].get("batteryLevel"), "sent_at": t.get("time")}
        else: 
            return None
    elif port in ("DETECTION_SENSOR_APP", "TEXT_MESSAGE_APP"): # SOS
        text = d.get("text", "")
        if port == "DETECTION_SENSOR_APP":
            is_sos = "detected" in text
        else:
            is_sos = text.startswith("SOS")

        ev |= {"kind": "text", "text": text, "is_sos": is_sos}

    elif port == "NODEINFO_APP":
        u = d.get("user", {})
        ev |= {"kind": "nodeinfo", "long_name": u.get("longName"),
               "short_name": u.get("shortName")}
    else: 
        return None

    return ev


