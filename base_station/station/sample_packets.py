"""Record raw packets to tests/samples.jsonl."""
import json, pathlib, time
from pubsub import pub
from .radio import make_radio

SAMPLES = pathlib.Path(__file__).parent / "tests" / "samples.jsonl"

def on_rx(packet, interface):                         
    print(packet.get("decoded", {}).get("portnum"))       
    with SAMPLES.open("a") as f:
        f.write(json.dumps(packet, default=str) + "\n")  

def main():
    pub.subscribe(on_rx, "meshtastic.receive")                      
    iface = make_radio()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        iface.close()                                 
if __name__ == "__main__":
    main()