"""
store.py

keep current state of each firefighter (for page) and raw log of every packet 

"""
import json, pathlib, sqlite3, threading

SCHEMA = pathlib.Path(__file__).with_name("schema.sql")
NODE_FIELDS = ("long_name", "short_name", "lat", "lon", "temp_c", 
               "humidity", "voltage", "battery", "snr", "rssi", "hops")

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row

        self.lock = threading.Lock()
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA.read_text())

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

            self.db.execute(f"INSERT INTO nodes ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
                            f" ON CONFLICT (node) DO UPDATE SET {', '. join(f'{c}=excluded.{c}' for c in cols[1:])}",
                            list(row.values()))
            return True
                        

    def nodes(self):
        """Returns list of dicts of all nodes"""
        with self.lock:
            return [dict(r) for r in self.db.execute("SELECT * FROM nodes ORDER BY node")]

    def touch_node(self, node, now, **fields):
        """Create or refresh a node row without logging a packet (used for the base's own radio)"""
        row = {"node": node, "last_heard": now, "source": "real"}
        row |= {k: v for k, v in fields.items() if k in NODE_FIELDS and v is not None}
        cols = list(row)
        with self.lock, self.db:
            self.db.execute(f"INSERT INTO nodes ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
                            f" ON CONFLICT (node) DO UPDATE SET {', '.join(f'{c}=excluded.{c}' for c in cols[1:])}",
                            list(row.values()))

    def set_position(self, name, lat, lon, now):
        """Overwrite the position of the node whose long or short name is `name`.
        Returns that node's id, or None if no such node has been heard yet"""
        with self.lock, self.db:
            row = self.db.execute("SELECT node FROM nodes WHERE long_name = ? OR short_name = ?"
                                  " ORDER BY last_heard DESC LIMIT 1", (name, name)).fetchone()
            if row is None:
                return None
            self.db.execute("UPDATE nodes SET lat = ?, lon = ?, last_position_at = ? WHERE node = ?",
                            (lat, lon, now, row["node"]))
            return row["node"]

    def open_alarm(self,node, kind, now):
        """Returns new alarm as dict"""
        with self.lock, self.db:
            cur = self.db.execute("SELECT * FROM alarms WHERE node = ? AND kind = ? AND cleared_at IS NULL", (node ,kind,))
            row = cur.fetchone()

            if row is not None:
                # alarm already open
                return None
            else:
                # update and return dict
                cur = self.db.execute("INSERT INTO alarms (node, kind, raised_at)"
                                "VALUES (?, ?, ?)",
                                (node, kind, now))
                new_id = cur.lastrowid
                cur = self.db.execute("SELECT * FROM alarms WHERE id = ?", (new_id,))
                row = cur.fetchone()
                return dict(row) if row else None
        

    def clear_alarm(self, node, kind, now):
        """Sets open alarm as cleared"""
        with self.lock, self.db:
            self.db.execute("UPDATE alarms SET cleared_at = ? WHERE node = ? AND kind = ? AND cleared_at IS NULL", 
                            (now, node, kind,))
        

    def ack_alarm(self, alarm_id, now):
        """Sets open alarm as acked"""
        with self.lock, self.db:
            self.db.execute("UPDATE alarms SET acked_at = ? WHERE id = ? AND acked_at IS NULL", 
                            (now, alarm_id,))

    def resolve_alarm(self, alarm_id, now):
        """Closes open SOS alarm"""
        with self.lock, self.db:
            cur = self.db.execute("UPDATE alarms SET cleared_at = ? WHERE id = ? AND kind = 'sos' AND cleared_at IS NULL",
                    (now, alarm_id))
            return cur.rowcount == 1

    def open_alarms(self):
        """Returns list of dicts of of all open alarms"""
        with self.lock:
            return[dict(r) for r in self.db.execute("SELECT * FROM alarms WHERE cleared_at IS NULL ORDER BY raised_at")]

    def log_retreat(self, now, text, ok, error):
        """Log retreat message"""
        with self.lock, self.db:
            self.db.execute("INSERT INTO retreats (sent_at, text, ok, error)"
                            "VALUES(?, ?, ?, ?)",
                            (now, text, ok, error))