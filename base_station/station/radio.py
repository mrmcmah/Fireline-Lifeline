""""
radio.py

fake radio, backend without hardware

"""
import time
from pubsub import pub
from meshtastic.tcp_interface import TCPInterface

def make_radio(kind="tcp", host = "localhost"):
    if kind == "tcp":
        return(TCPInterface(hostname=host))
    raise ValueError(f"unknown radio kind: {kind}")
