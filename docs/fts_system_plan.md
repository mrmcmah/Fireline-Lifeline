# Base Station System Plan: FreeTAKServer

How to stand up and run FreeTAKServer (FTS) on the base station so that
telemetry from the MeshStick appears on a TAK map. For the architecture and the
reasons behind it, see [../../docs/software_stack.md](../../docs/software_stack.md).

## 1. What runs on the base station

```
MeshStick ──USB──▶ meshtasticd ──TCP 4403──▶ CoT bridge ──TCP 8087──▶ FreeTAKServer ──▶ FTS UI / Webmap (browser)
                                                                                    ──▶ ATAK clients (8087 / 8089)
```

Everything runs on one machine, the **bridge host**, which sits in the
vehicle. Relaying to a remote WFTAK server over backhaul is out of scope for
now (Section 9).

| Component | Role | Source |
|---|---|---|
| MeshStick | USB LoRa radio (CH341 USB-to-SPI + SX1262). It has no processor or firmware of its own | Elecrow, off-the-shelf |
| meshtasticd | Meshtastic running natively on the host. It drives the MeshStick and is the base node on the mesh | Meshtastic, open source |
| CoT bridge | Converts Meshtastic position and telemetry packets into CoT events and sends them to FTS | **We build this** (Python, `base_station/bridge/`) |
| FreeTAKServer | Local TAK server and the on-scene source of truth | FreeTAKTeam, open source |
| FTS UI | Admin dashboard for users, data packages and server health | Installed with FTS |
| Webmap | Browser map of live CoT events (`http://<ip>:1880/tak-map`) | Node-RED flow installed by ZeroTouch |

## 2. Bridge host hardware

- **Machine:** a ruggedized laptop that the agency already has. We don't
  procure base-station computing hardware. It needs a free USB port for the
  MeshStick.
- **OS:** Ubuntu 22.04, FTS's main supported OS. The ZeroTouch installer is
  Linux-only, so if the agency laptop runs Windows, it needs Ubuntu installed
  (dedicated or dual-boot) before the base-station software can be set up.
- **Power:** the vehicle's laptop charger. The laptop battery acts as a
  built-in UPS, so short vehicle power cuts don't take the base station down
  or corrupt the database. All services start at boot (Section 6), so the
  only manual step is opening the laptop and powering it on.
- **Network:** a local WiFi/Ethernet LAN in the vehicle for viewers (laptops,
  ATAK phones). No backhaul uplink is needed while the remote relay is out of
  scope.

### Antenna and mounting

The base node's range depends mostly on where its antenna is. **Keep the
MeshStick inside the vehicle and run coax to an antenna on the roof.**

- **Get the antenna outside the vehicle.** The steel body blocks much of the
  915 MHz signal, so a MeshStick with its stock antenna inside the cab gives up
  a lot of range. Moving the antenna outside is the biggest single gain.
- **Height mainly helps by clearing obstacles.** 915 MHz LoRa needs a fairly
  clear line of sight. Radio horizon is roughly
  `d (km) ≈ 4.12 × (√h_base + √h_wearer)` with heights in metres. For a wearer
  at 1.5 m:

  | Base antenna height | Approx. radio horizon |
  |---|---|
  | 1.5 m (inside cab) | ~10 km, before vehicle-body loss |
  | 2.5 m (roof) | ~11.5 km |
  | 8 m (telescoping mast) | ~16.7 km |

  Terrain and smoke-free line of sight usually limit range well before the
  horizon does. A roof mount mainly gets the antenna out of the metal body and
  above nearby clutter. A mast, deployed while the vehicle is parked, is the
  upgrade that makes a large difference.
- **Parts:**
  - a 915 MHz antenna on a magnetic or NMO roof mount;
  - low-loss coax (LMR-240 or LMR-400), kept as short as the route allows;
  - an adapter to the MeshStick's SMA connector.

  A few metres of LMR-240/400 costs about 1 dB. Avoid long runs of RG-58,
  which loses roughly four times as much per metre as LMR-400 at 915 MHz.
- **Don't put the MeshStick itself on the roof.** It's an unsealed plastic USB
  stick. A sun-baked roof near a fire can exceed its temperature rating, and
  plain USB 2.0 cables top out around 5 m. Coax and an antenna are passive and
  much more rugged.
- **When to move the radio up instead:** if a tall mast makes the coax run long
  enough that its loss becomes significant, put a weatherproof radio node at
  the top of the mast and run USB or Ethernet down to the host.
- **Always connect the antenna (and its coax) before plugging in the
  MeshStick.** Transmitting into an open connector can damage the radio's
  amplifier. Check the SMA connection is tight after mounting or moving the
  antenna.

## 3. Install FTS (one-time, before deployment)

> **Install with internet access, before the host goes to the field.** Both
> install methods download packages. After installation, FTS runs fully
> offline.

### Option A: ZeroTouch installer (recommended)

Installs FTS, the FTS UI, Node-RED, a video server and a Mumble voice server,
and sets them all up as systemd services. The Webmap is not a separate
service: it is a Node-RED flow
([FreeTAKHub-Webmap](https://github.com/FreeTAKTeam/FreeTAKHub-Webmap)) that
the installer imports into Node-RED. Besides apt and pip, the install pulls
from GitHub and npm, so it needs internet access.

```bash
sudo apt update && sudo apt upgrade -y

# Pass the IP that clients on the vehicle LAN will use to reach this host
wget -qO - bit.ly/freetakhub2 | sudo bash -s -- --ip-addr <BRIDGE_HOST_LAN_IP>
```

The same script without the short link:
`https://raw.githubusercontent.com/FreeTAKTeam/FreeTAKHub-Installation/main/scripts/easy_install.sh`

Always pass `--ip-addr`. Without it, the installer looks up the host's
*public* IP from `ifconfig.me` and configures FTS and Node-RED with that.

Then disable the extras we don't use (Section 9):

```bash
sudo systemctl disable --now mumble-server.service rtsp-simple-server.service
```

#### Check the Webmap's FTS address

The Webmap flow ships with two config nodes that both set its FTS address: one
points at `127.0.0.1`, the other at a public FreeTAK server (`204.48.30.216`).
Whichever runs last wins. After install, open the Node-RED editor
(`http://<ip>:1880`), find the **FTH Global Config** nodes, and make sure
`FTH_FTS_URL` is `127.0.0.1` in both. Set `FTH_FTS_API_Auth` to a real FTS API
token instead of the placeholder `token`. Deploy, then confirm markers appear
(Section 5).

#### Offline map tiles

The Webmap's base layers (Esri, OpenStreetMap, OpenTopoMap) are all online
tile servers. **Without internet, markers draw on a blank background.** Before
deployment, download tiles for the operating area (for example as an MBTiles
file covering Michigan at the zoom levels crews need), store them on the host,
and point the Webmap's worldmap node at the local tiles. Which tile source and
how much coverage to take are still open (Section 9).

### Option B: Manual pip install (FTS + UI only)

Use this if ZeroTouch's system changes cause problems, or if only the core
server is wanted. It does not install the Webmap.

```bash
sudo apt update && sudo apt install -y python3 python3-pip python3-dev \
    python3-setuptools build-essential python3-gevent python3-lxml libcairo2-dev
sudo pip3 install wheel pycairo
sudo python3 -m pip install FreeTAKServer[ui]
pip check FreeTakServer          # expect "No broken requirements found."

# First run starts a config wizard (defaults are fine; set the server IP)
sudo python3 -m FreeTAKServer.controllers.services.FTS
```

The wizard writes `/opt/fts/FTSConfig.yaml` and the SQLite database
`/opt/fts/FTSDataBase.db`. Logs go to `/opt/fts/Logs`.

### Install meshtasticd (drives the MeshStick)

Install `meshtasticd` by following the
[Meshtastic Linux install guide](https://meshtastic.org/docs/software/linux/installation/).
Then enable the MeshStick's radio config:

```bash
sudo cp /etc/meshtasticd/available.d/lora-usb-meshstick-1262.yaml /etc/meshtasticd/config.d/
sudo systemctl enable --now meshtasticd
```

The MeshStick identifies itself over USB, so meshtasticd picks the right radio
settings automatically. **Always attach the antenna before plugging the
MeshStick in.** Transmitting without an antenna can permanently damage the
radio's amplifier.

### Use a static IP

FTS and its clients find each other by IP. Give the bridge host a **static IP
on the vehicle LAN** and use that same address for `--ip-addr`, in
`FTSConfig.yaml`, and in ATAK connection profiles. If the IP changes later, all
three have to be updated.

## 4. Ports

| Port | Service | Who connects |
|---|---|---|
| 8087/tcp | CoT, plaintext | CoT bridge, Webmap, ATAK (test/dev) |
| 8089/tcp | CoT, SSL | ATAK (normal use) |
| 8080/tcp | Data packages, plaintext | ATAK |
| 8443/tcp | Data packages, SSL | ATAK |
| 19023/tcp | REST API + websocket | FTS UI, Webmap |
| 5000/tcp | FTS UI (`http://<ip>:5000/index`) | Browser |
| 1880/tcp | Node-RED editor and Webmap (`/tak-map`), ZeroTouch only | Browser |
| 4403/tcp | meshtasticd client API | CoT bridge, Meshtastic CLI (localhost only) |

Open these ports to the vehicle LAN only, never to any internet-facing
interface:

```bash
sudo ufw allow from <VEHICLE_LAN_SUBNET> to any port 8087,8089,8080,8443,19023,5000,1880 proto tcp
```

Default login for the FTS UI and Node-RED is `admin` / `password`. **Change it
before field use.**

## 5. Bring-up and verification

Each step proves one link in the pipeline before the next one is added.

1. **Services are running.** For a ZeroTouch install:
   ```bash
   sudo systemctl status fts.service fts-ui.service nodered.service
   ```
2. **The UI is reachable.** Open `http://<ip>:5000/index` from another device
   on the vehicle LAN and log in.
3. **FTS accepts CoT.** Without any radio hardware, send a hand-written CoT
   event and check that the marker appears on the Webmap
   (`http://<ip>:1880/tak-map`). If it doesn't, recheck the Webmap's FTS
   address (Section 3):
   ```bash
   cat <<'EOF' | nc -q 1 <ip> 8087
   <event version="2.0" uid="test-node-01" type="a-f-G-U-C" how="m-g"
          time="2026-01-01T00:00:00Z" start="2026-01-01T00:00:00Z" stale="2030-01-01T00:00:00Z">
     <point lat="44.0" lon="-121.3" hae="0" ce="10" le="10"/>
     <detail><contact callsign="TEST-01"/></detail>
   </event>
   EOF
   ```
   Replace the `time`, `start` and `stale` values with real timestamps. The
   `stale` time must be in the future, or FTS may drop the event.
4. **meshtasticd is running the MeshStick.** Check the service, then query
   it with the Meshtastic CLI:
   ```bash
   sudo systemctl status meshtasticd
   pip install meshtastic
   meshtastic --host localhost --info
   ```
   Make sure it uses the same channel name and key as the wearable nodes.
   Within one position-broadcast interval, the other nodes should show up in
   its node list.
5. **The bridge is running.** Start the CoT bridge (Section 7). Live nodes
   should now appear on the Webmap with the same callsigns as in the
   Meshtastic node list.
6. **(Stretch) ATAK connects.** Create a client connection data package in the
   FTS UI and import it on an Android phone. Connect over 8089 (SSL).

## 6. Running it in the field

- **Start on boot.** ZeroTouch already enables `fts`, `fts-ui` and `nodered`
  as systemd services, and `meshtasticd` was enabled in Section 3. Add the
  CoT bridge as its own unit so the whole stack
  comes up when the vehicle powers up, without anyone touching a keyboard:
  ```ini
  # /etc/systemd/system/cot-bridge.service
  [Unit]
  Description=Meshtastic to CoT bridge
  After=network-online.target fts.service meshtasticd.service
  Wants=fts.service meshtasticd.service

  [Service]
  ExecStart=/opt/cot-bridge/venv/bin/python /opt/cot-bridge/bridge.py
  Restart=always
  RestartSec=5

  [Install]
  WantedBy=multi-user.target
  ```
  Then run `sudo systemctl enable --now cot-bridge.service`.
- **The bridge never opens the USB device itself.** It talks to meshtasticd
  over TCP, so USB renumbering doesn't affect it.
- **Health check before going in:** all five services show `active (running)`,
  the Webmap shows every crew node, and the bridge heartbeat marker is
  current. Check the heartbeat in ATAK if one is connected. The Webmap ignores
  CoT `stale` times and only drops a marker after a fixed timer (Section 7),
  so a marker still on the Webmap doesn't prove the bridge is alive.
- **Logs:** `journalctl -u fts -u meshtasticd -u cot-bridge -f` and `/opt/fts/Logs`.
- **Clean shutdown:** shut the laptop down normally at the end of an incident.
  Don't let the battery run flat while it's running, because a hard power cut
  can corrupt the SQLite database. Turn off sleep-on-lid-close (and any
  battery-saving sleep while on charger power) so the base station keeps
  running with the laptop closed and stowed.

## 7. CoT bridge requirements

This is the one piece of software we have to write. It will be a **Python**
service in [`base_station/bridge/`](../bridge/). Python fits because the
Meshtastic client library is Python. It needs to do the following:

- Connect to meshtasticd with the Meshtastic Python API
  (`meshtastic.tcp_interface.TCPInterface("localhost")`) and subscribe to
  received position and telemetry packets. Reconnect if meshtasticd restarts.
- Map each Meshtastic node to a CoT event: a stable `uid` per node ID, the
  `callsign` from the node's long or short name, `point` from position,
  temperature in `<detail>`, and a `stale` time of about 2–3 broadcast
  intervals so markers for silent nodes go stale on the map.
- Send the events to FTS over TCP 8087 on `localhost` and reconnect
  automatically if FTS restarts.
- Send a periodic **heartbeat** CoT event for the gateway itself, so a stale
  marker shows that the bridge is down.
- Read its configuration (FTS host/port, meshtasticd host, heartbeat interval)
  from a config file, not hard-coded values.
- **Give every node a unique callsign.** The Webmap uses the callsign as each
  marker's unique key, so two nodes with the same name overwrite each other.
  If two Meshtastic names collide, add a suffix such as the last four hex
  digits of the node ID.
- **Skip positions without a GPS fix.** Don't send an event for a node that
  reports 0,0 or has no position. The Webmap scatters 0,0 points around Null
  Island in the Gulf of Guinea instead of hiding them.
- Always include `<point>` and a `<detail>` with `<contact callsign=…>`. The
  Webmap drops events that are missing either one.

Note that the Webmap does not honor CoT `stale` times. It removes a marker on
its own fixed timer (600 s or 3600 s, depending on the flow version), so
"stale marker means silent node" holds in ATAK but not on the Webmap.

Deferred with the remote relay: a persistent local queue that holds events
until a remote WFTAK confirms receipt (see
[software_stack.md](../../docs/software_stack.md#failure-gateway-has-mesh-connectivity-but-loses-backhaul-wificellsatcomm-link-down)).

## 8. Troubleshooting

| Symptom | Check |
|---|---|
| UI loads but shows no server data | FTS isn't running, or port 19023 is blocked: check `systemctl status fts` and the firewall |
| Hand-written CoT doesn't appear | `stale` time is in the past, or the event was sent to the wrong IP/port |
| `meshtastic --host localhost --info` fails | meshtasticd isn't running, or the MeshStick config isn't in `config.d`: check `journalctl -u meshtasticd` |
| Nodes appear in the Meshtastic node list but not on the map | Bridge isn't running or can't reach FTS on 8087: check `journalctl -u cot-bridge` |
| Webmap shows no markers, but ATAK or the FTS UI does | Webmap is pointed at the wrong FTS: check `FTH_FTS_URL` in Node-RED (Section 3) |
| Webmap markers on a blank background | No internet and no offline tiles loaded (Section 3) |
| Two nodes flicker into one marker on the Webmap | Duplicate callsigns (Section 7) |
| ATAK won't connect over SSL | Server IP in the certificate/data package doesn't match the host's current IP |

## 9. Decisions

### Closed

- **Bridge host hardware:** an agency-provided ruggedized laptop running
  Ubuntu 22.04 (Section 2).
- **Remote WFTAK relay:** out of scope for now. The base station serves the
  on-scene picture only. Revisit federation versus a bridge-side relay queue
  if command-post visibility becomes a requirement.
- **CoT bridge:** Python, in `base_station/bridge/` (Section 7).
- **ZeroTouch extras:** keep Node-RED, because the Webmap is a Node-RED flow.
  Disable Mumble (`mumble-server.service`) and the video server
  (`rtsp-simple-server.service`), since we have no IP voice or video sources.
  Service names confirmed against the installer's Ansible roles
  (FreeTAKHub-Installation, Sep 2024).

### Open

- **Antenna:** baseline is a roof-mounted 915 MHz antenna fed by coax. Kept
  open: which antenna (gain/pattern) to use, and whether to add a telescoping
  mast if field tests show range is lacking.
- **Offline map tiles:** which source (imagery vs. topo; USGS topo suits
  wildland work) and what coverage (whole state at low zoom plus high zoom
  for DNR fire regions, or loaded per incident). This drives disk space and
  how much prep happens before deployment.
- **Webmap flow version:** the installer imports `freetakhub_webmap.json`,
  which the Webmap repo marks deprecated in favor of
  `freetakhub_webmap_v5.json`. Decide whether to stay on the installed flow or
  import v5 by hand.

## References

- [FTS manual installation](https://freetakteam.github.io/FreeTAKServer-User-Docs/Installation/mechanism/Manual/Installation/)
- [FTS ZeroTouch installation](https://freetakteam.github.io/FreeTAKServer-User-Docs/Installation/mechanism/Ansible/ZeroTouchInstall/)
- [FreeTAKHub-Installation repo](https://github.com/FreeTAKTeam/FreeTAKHub-Installation)
- [FreeTAKHub-Webmap flows](https://github.com/FreeTAKTeam/FreeTAKHub-Webmap)
- [node-red-contrib-web-worldmap](https://flows.nodered.org/node/node-red-contrib-web-worldmap) (map node the Webmap is built on, including local tile options)
- [FTS MainConfig reference (ports)](https://freetakteam-freetakserver.mintlify.app/configuration/main-config)
- [Connecting ATAK/WinTAK/iTAK clients](https://freetakteam-freetakserver.mintlify.app/guides/connecting-clients)
- [Meshtastic Python CLI](https://meshtastic.org/docs/software/python/cli/)
- [meshtasticd: MeshStick](https://meshtastic.org/docs/meshtasticd/hardware/radios/usb/meshstick/)
- [Meshtastic Linux install](https://meshtastic.org/docs/software/linux/installation/)
