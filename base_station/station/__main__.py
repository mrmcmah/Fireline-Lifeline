import threading, time
from pubsub import pub
from .app import create_app
from .parse import handle
from .radio import make_radio
from .status import check_event, check_lost
from .store import Store

BASE_LONG, BASE_SHORT = "Base", "BASE" # MeshStick's owner name; station_gps looks it up by this

store = Store("station.db")
listeners = [] # one queue per open /events stream

def push(alarms):
    for alarm in alarms:
        for q in list(listeners):
            q.put(alarm)

def on_rx(packet, interface):
    ev = handle(packet, interface.myInfo.my_node_num if interface.myInfo else None)
    if ev and store.record(ev): # false for duplicates
        push(check_event(store, ev, ev["received_at"]))

def own_node(iface):
    """Node id of the base's own radio (the MeshStick), or None"""
    return f"!{iface.myInfo.my_node_num:08x}" if iface.myInfo else None

def lost_loop(stop, iface):
    while not stop.wait(5):
        now = time.time()
        me = own_node(iface)
        if me and iface.isConnected.is_set(): # own packets are skipped, so heartbeat it here
            store.touch_node(me, now)
        push(check_lost(store, now))


def main():
    pub.subscribe(on_rx, "meshtastic.receive")
    iface = make_radio()
    me = own_node(iface)
    if me: # give the MeshStick (Base) its own row; station_gps fills in its position by name
        if (iface.getLongName(), iface.getShortName()) != (BASE_LONG, BASE_SHORT):
            iface.localNode.setOwner(long_name=BASE_LONG, short_name=BASE_SHORT)  # saved on the stick
        store.touch_node(me, time.time(), long_name=BASE_LONG, short_name=BASE_SHORT)
    stop = threading.Event()
    threading.Thread(target=lost_loop, args=(stop, iface), daemon=True).start()
    try:
        create_app(store, iface, listeners).run(host="127.0.0.1", port=8000, threaded=True)
    finally:
        stop.set()
        iface.close()

if __name__ == "__main__":
    main()