# Base Station Setup — MeshStick + meshtasticd

How to take a laptop with nothing installed to a working base node: a
**MeshStick** USB LoRa radio on the team mesh, with the wearables' positions
and temperatures visible in the Meshtastic web client. This needs some more work but these are the basic steps. I would perfer this as just one bootstrap strip, but these are the steps I followed.

## 1. Install meshtasticd

```
sudo add-apt-repository ppa:meshtastic/beta
sudo apt update
sudo apt install meshtasticd
```

Then, from the repo, set up a venv with the Meshtastic CLI (which also gives `configure_node.py` what it needs to setup our radios):

```
python3 -m venv .venv
.venv/bin/pip install meshtastic pyyaml
source .venv/bin/activate
```

## 2. Select the MeshStick radio

meshtasticd ships ready-made radio configs in `/etc/meshtasticd/available.d/`.
Enable the MeshStick one:

```
sudo cp /etc/meshtasticd/available.d/lora-usb-meshstick-1262.yaml /etc/meshtasticd/config.d/
```

It sets the SX1262 pins and limits transmit power to the MeshStick's 22 dBm.

## 3. Turn on the web client

In `/etc/meshtasticd/config.yaml`, uncomment `Port` and `RootPath` under
`Webserver:`:

```yaml
Webserver:
  Port: 9443 # Port for Webserver & Webservices
  RootPath: /usr/share/meshtasticd/web # Root Dir of WebServer
```

## 4. Start meshtasticd

**Attach the antenna first.** Once the region is set in step 5 the radio
transmits, and transmitting without an antenna can damage the SX1262.

Plug in the MeshStick, then:

```
sudo systemctl enable --now meshtasticd
journalctl -u meshtasticd -f
```

The log should show the SX1262 being found. If it isn't, check that the stick
is on USB:

```
lsusb | grep 1a86:5512      # QinHeng CH341
```

Check the node answers:

```
meshtastic --host localhost --info
```

## 5. Put it on the team mesh

From the repo, apply the base config:

```
node/configure_node.py node/base_config.yaml localhost "Base"
```

[base_config.yaml](../node/base_config.yaml) gives the base the same channel
and LoRa settings as the wearables (US, LONG_FAST, team channel). Without the
same channel the base hears the wearables but can't decrypt them.

## 6. Open the web client

Browse to **https://localhost:9443** and accept the self-signed certificate
warning.

- **Positions:** the **Map** page.
- **Temperature:** each node on the **Nodes** page, as environment telemetry.

Phones can connect too. In the Meshtastic app, add a **Network (TCP)** node
with the laptop's IP (`hostname -I`). The laptop's firewall must allow port
4403 (`sudo ufw allow 4403/tcp`).

## Calling a retreat

The base is the only node that calls a retreat. It sends a channel message
containing the bell character, which sounds every wearable's buzzer. We need to 

## Reading Panic buttons

The base station is the only thing that reads this but the nodes buttons send the message 'SOS' over the network and we can decode this message on the base stations side and rely them to TAK