## Base Node Software Stack
A MeshStick USB LoRa radio connected to the base-station computer and operated through meshtasticd. meshtasticd publishes the mesh over MQTT to OpenTAKServer, whose Meshtastic support converts positions, telemetry and messages to Cursor on Target (CoT) events. Retreat calls go the other way with `retreat.sh`. Setup: [docs/base_station_setup.md](../docs/base_station_setup.md). No custom base-station hardware is required.

## System Dataflow Overview
```
Wearable node (GPS + temp sensor, LoRa + BLE)  ◀── mesh peers ──▶  Wearable node
        │  LoRa mesh (multi-hop, 915 MHz)
        ▼
MeshStick, USB into the bridge machine (on the vehicle)
        │
        ▼
meshtasticd (MQTT gateway)
        │  MQTT, RabbitMQ :1883, topic opentakserver/#
        ▼
OpenTAKServer (local)
Receives and distribues firefighter position events
```


## Dev References

### OpenTAKServer

- [OpenTAKServer Documentation](https://docs.opentakserver.io/)
- [OpenTAKServer API Reference](https://docs.opentakserver.io/ots_api.html)
- [OpenTAKServer Configuration](https://docs.opentakserver.io/configuration.html)
- [OpenTAKServer GitHub](https://github.com/brian7704/OpenTAKServer)
- [OpenTAKServer Docker Deployment](https://github.com/9M2PJU/9M2PJU-OpenTAKServer-Docker)

### Cursor on Target (CoT)

- [PyTAK Documentation](https://pytak.readthedocs.io/en/latest/)
- [PyTAK Examples](https://pytak.readthedocs.io/en/latest/examples/)
- [PyTAK GitHub](https://github.com/snstac/pytak)
- [Python XML ElementTree](https://docs.python.org/3/library/xml.etree.elementtree.html)

### Meshtastic

- [Meshtastic Python API](https://python.meshtastic.org/)
- [TCPInterface Source](https://github.com/meshtastic/python/blob/master/meshtastic/tcp_interface.py)
- [Meshtastic Python GitHub](https://github.com/meshtastic/python)

### Python Libraries

- [PyPubSub Documentation](https://pypubsub.readthedocs.io/en/stable/)