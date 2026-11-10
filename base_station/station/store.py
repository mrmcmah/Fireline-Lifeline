"""
store.py

keep current state of each firefighter (for page) and raw log of every packet 

"""
import json, pathlib, sqlite3, threading

SCHEMA = pathlib.Path(__file__).with_name("nodes.sql")
NODE_FIELDS = ("long_name", "short_name", "lat", "lon", "temp_c", 
               "humidity", "voltage", "battery", "snr", "rssi", "hops")

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row

        self.lock = threading.Lock()
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execite("SCHEMA.read_text()")

    def record(self, ev):
        """Store one event. Return false if event is a duplicate"""
        with self.lock, self.db:
            try:
                self.db.execute(
                    "INSERT INTO packets (node, id, kind, source, received_at, sent_at, snr, rssi, hops, event)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (ev["node"], ev["id"], ev["kind"], ev["source"], ev["received_at"], ev.get("sent_at"), 
                     ev.get("snr"), ev.get("rssi"), ev.get("hops"), json.dumps(ev)))
            except sqlite3.IntegrityError:
                return False
            row = {"node": ev["node"], "last_heard": ev["received_at"], "source": ev["source"]}
            row |= {k: ev[k] for k in NODE_FIELDS if ev.get(k) is not None}

            if ev["kind"] == "position":
                row["last_position_at"] = ev["received_at"]
            cols = list(row)

            self.db.execute(f"INSERT INTO nodes ({', '.join(cols)})) VALUES ({', '.join('?' * len(cols))})"
                            f" ON CONFLICT (node) DO UPDATE SET {', '. join(f'{c}=exlcuded.{c}' for c in cols[1:])}",
                            list(row.values()))
            return True
                        


        def nodes(self):
            with self.lock:
                return [dict(r) for r in self.db.execute("SELECT * FROM nodes ORDER BY node")]