""""
status.py

"""

HEARTBEAT = 300 #env telemetry interval

STALE = 2 * HEARTBEAT # Stale after 10 minutes

LOST = 3 * HEARTBEAT # Lost after 15 minutes

HEAT_ON, HEAT_OFF = 70.0, 55.0

def node_status(last_heard, now):
    age = now - last_heard
    if age < STALE:
        return "live"

    return "stale" if age < LOST else "lost"

def check_event(store, ev, now):
    """Alarms raised by one new event. Return new ones"""
    new = []
    if ev.get("is_sos"):
        new.append(store.open_alarm(ev["node"]), "sos", now)
    temp = ev.get("temp_c")
    if temp is not None:
        if temp >= HEAT_ON:
            new.append(store.open_alarm(ev["node"], "heat", now))
        elif temp < HEAT_OFF:
            store.clear_alarm(ev["node"], "heat", now)
    store.clear_alarm(ev["node"], "lost", now) #Packet means node is back

    return [a for a in new if a]
    #open_alarm returns None if already open

def check_lost(store, now):
    """Runs every few seconds. Returns new lost alarms"""
    new = [store.open_alarm(n["node"], "lost", now) for n in store.nodes() if node_status(n["last_heard"], now) == "lost"]
    return [a for a in new if a]
    