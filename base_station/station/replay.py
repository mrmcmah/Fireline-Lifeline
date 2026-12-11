import json, pathlib
from .parse import handle
from .store import Store
from .status import check_event

# Start fresh each time
db = pathlib.Path(__file__).with_name("replay.db")
for suffix in ("", "-wal", "-shm"):
    db.with_name(db.name + suffix).unlink(missing_ok=True)


store = Store(str(db))

SAMPLES = pathlib.Path(__file__).parent / "tests" / "samples.jsonl"
stored, duplicates, skipped = 0, 0, 0

for line in SAMPLES.read_text().splitlines():
    try:
        packet = json.loads(line)
    except json.JSONDecodeError:
        skipped += 1
        continue
    ev = handle(packet)
    if ev is None:
        skipped += 1
        continue
    if not store.record(ev):
        duplicates += 1
        continue
    else:
        for a in check_event(store, ev, ev["received_at"]):
            print(a["kind"], a["node"])
        stored += 1

print(f"stored packets: {stored} | duplicate packets: {duplicates}  | skipped packets {skipped} \n")

for node in store.nodes():
    print(f"long_name :{node['long_name'] or node['node']} temp_c :{node["temp_c"]} last_heard: {node["last_heard"]}")
        
