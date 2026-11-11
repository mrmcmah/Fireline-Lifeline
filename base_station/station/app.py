"""
app.py

The custom web api woohoo
"""
import json, queue, threading, time
from flask import Flask, Response, jsonify, request
from .status import node_status


COOLDOWN = 10 # seconds between retreat calls

def create_app(store, iface, listeners):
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
        return jsonify(nodes=rows, alarms=store.open_alarms, now=now)

    @app.get("/events")
    def events():
        pass

    @app.post("/retreat")
    def retreat():
        pass

    return app