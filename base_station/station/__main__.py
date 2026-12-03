import threading, time
from pubsub import pub
from .app import create_app
from .parse import handle
from .radio import make_radio
from .status import check_event, check_lost
from .store import Store
#from .gps import read_loop

store = Store("station.db")
listeners = [] # one queue per open /events stream
base = {} # latest base station fix

def push(alarms):
    for alarm in alarms:
        for q in list(listeners):
            q.put(alarm)

def on_rx(packet, interface):
    ev = handle(packet, interface.myInfo.my_node_num if interface.myInfo else None)
    if ev and store.record(ev): # false for duplicates
        push(check_event(store, ev, ev["received_at"]))

def on_gps(lat, lon):
    base["fix"] = {"lat": lat, "lon": lon, "at": time.time()}

def lost_loop(stop):
    while not stop.wait(5):
        push(check_lost(store, time.time()))


def main():
    pub.subscribe(on_rx, "meshtastic.receive")
    iface = make_radio()
    stop = threading.Event()
    threading.Thread(target=lost_loop, args=(stop,), daemon=True).start()
    #threading.Thread(target=read_loop, args=(on_gps, stop), daemon=True).start()
    try:
        create_app(store, iface, listeners, base).run(host="127.0.0.1", port=8000, threaded=True)
    finally:
        stop.set()
        iface.close()

if __name__ == "__main__":
    main()