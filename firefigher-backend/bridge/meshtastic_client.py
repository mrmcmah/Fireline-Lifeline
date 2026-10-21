"""
meshtastic_client.py

Receives and parses Meshtastic packets

References
- Meshtastic Python API:
  https://python.meshtastic.org/
- TCP interface source
  https://github.com/meshtastic/python/blob/master/meshtastic/tcp_interface.py
- PyPubSub documentation
  https://pypubsub.readthedocs.io/en/stable/
"""
import meshtastic.tcp_interface
from pubsub import pub

def on_receive(packet, interface): # called when packet arrives
    print(f"Received: {packet}")

pub.subscribe(on_receive, "meshtastic.receive")

interface = meshtastic.tcp_interface.TCPInterface(hostname="local_host")

input("Listening for packets")
interface.close()