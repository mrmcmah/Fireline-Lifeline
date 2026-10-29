"""
tak_client.py

Sends CoT events to OpenTAKServer using PyTAK

OpenTAKServer's plain TCP CoT streaming port defaults to 8088
(8089 is TLS). Override with the TAK_COT_URL environment variable,
e.g. TAK_COT_URL=tls://192.168.1.50:8089
"""
import asyncio
import configparser
import os
import threading
import pytak

COT_URL = os.environ.get("TAK_COT_URL", "tls://127.0.0.1:8089")

_loop = None
_tx_queue = None
_ready = threading.Event()


async def _run_pytak():
    # Runs PyTAK's network workers; events put on tx_queue are sent to the server
    global _tx_queue
    config = configparser.ConfigParser()
    config["tak"] = {
        "COT_URL": COT_URL, 
        "PYTAK_NO_HELLO": "1",
        "PYTAK_TLS_CLIENT_CERT": os.environ["PYTAK_TLS_CLIENT_CERT"],
        "PYTAK_TLS_CLIENT_CAFILE": os.environ["PYTAK_TLS_CLIENT_CAFILE"],
        "PYTAK_TLS_CLIENT_PASSWORD": os.environ["PYTAK_TLS_CLIENT_PASSWORD"],
        "PYTAK_TLS_SERVER_EXPECTED_HOSTNAME": "opentakserver",
        }
    clitool = pytak.CLITool(config["tak"])
    await clitool.setup()
    _tx_queue = clitool.tx_queue
    _ready.set()
    await clitool.run()


def _thread_main():
    global _loop
    _loop = asyncio.new_event_loop()
    asyncio.set_event_loop(_loop)
    _loop.run_until_complete(_run_pytak())


def start_tak():
    if _ready.is_set() or (_loop is not None):
        return
    threading.Thread(target=_thread_main, daemon=True).start()
    if not _ready.wait(timeout=10):
        raise RuntimeError(f"Could not connect to TAK server at {COT_URL}")


def update_tak(cot_event):
    """Send one CoT event (XML bytes) to the TAK server"""
    if cot_event is None:
        return
    start_tak()
    asyncio.run_coroutine_threadsafe(_tx_queue.put(cot_event), _loop)