"""
app.py

The custom web api woohoo
"""
import json, queue, threading, time
from flask import Flask, Response, jsonify, request
from .status import node_status


COOLDOWN = 10 # seconds between retreat calls

def create_app(store, iface, listeners, base):
    app = Flask(__name__, static_folder="static")
    retreat_lock = threading.Lock()
    last_retreat = [0.0]

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/nodes")
    def nodes():
        now = time.time()
        rows = [n | {"status": node_status(n["last_heard"], now)} for n in store.nodes()]
        return jsonify(nodes=rows, alarms=store.open_alarms(), now=now, base=base.get("fix"))

    @app.get("/events")
    def events():
        q = queue.Queue()
        listeners.append(q)
        def stream():
            try:
                yield ": connected\n\n"

                while True:
                    try:
                        yield f"data: {json.dumps(q.get(timeout=15))}\n\n"
                    except queue.Empty:
                        yield ": ping\n\n"
            finally:
                listeners.remove(q)
        return Response(stream(), mimetype="text/event-stream")

    @app.get("/history")
    def history_page():
        return app.send_static_file("history.html")

    @app.get("/positions")
    def positions():
        hours = request.args.get("hours", 24, type=float)
        return jsonify(store.positions(request.args.get("node"), time.time() - hours * 3600))

    @app.post("/alarms/<int:alarm_id>/ack")
    def ack(alarm_id):
        store.ack_alarm(alarm_id, time.time())
        return jsonify(ok=True)
    
    @app.post("/retreat")
    def retreat():
        body = request.get_json(silent=True) or {}
        if body.get("confirm") is not True:
            return jsonify(sent=False, error="confirm required"), 400
        text = str(body.get("text") or "RETREAT").strip()
        if len(text.encode()) > 200:
            return jsonify(sent=False, error="message too long"), 400
        with retreat_lock: # one retreat every 10 seconds
            now = time.time()
            if now - last_retreat[0] < COOLDOWN:
                return jsonify(sent=False, error="cooldown"), 429
            try:
                iface.sendText("\a" + text) # bell character
                ok, err = True, None
                last_retreat[0] = now #cooldown after successful send
            except Exception as e:
                ok, err= False, str(e)
        store.log_retreat(now, text, ok, err)
        
        if not ok:
            return jsonify(sent=False, error=err), 502
        return jsonify(sent=True, confirmed=False, at=now)

    @app.post("/alarms/<int:alarm_id>/resolve")
    def resolve(alarm_id):
        if not store.resolve_alarm(alarm_id, time.time()):
            return jsonify(ok=False, error="SOS not open"), 404
        return jsonify(ok=True)

    @app.delete("/nodes/<node>")
    def remove(node):
        if not store.remove_node(node, time.time()):
            return jsonify(ok=False, error="unknown node or open SOS"), 409
        return jsonify(ok=True)
    

    return app