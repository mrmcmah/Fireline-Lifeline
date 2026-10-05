# Local TAK Integration — Software Overview

High-level plan for the software and techniques behind getting firefighter
GPS/temperature data from the LoRa mesh onto a map, running entirely on local
hardware.

## Architecture

```
Personnel node (GPS + BME280 temp, BLE radio)  ◀── mesh peers ──▶  Personnel node
        │  LoRa mesh (multi-hop)
        ▼
Base node — MeshStick (USB LoRa radio) driven by meshtasticd on the bridge machine
        │
        ▼
CoT bridge — translates mesh telemetry into TAK's data format,
        │  queues locally if the server is unreachable, emits a heartbeat
        ▼
FreeTAKServer — runs locally on/near the vehicle, source of truth on-scene
        │
        ├─▶ Browser-based Webmap        (quick verify)
        ├─▶ ATAK client (Android)       (stretch goal)
        └─▶ WiFi/cell/satcomm backhaul → remote/command-post WFTAK (best-effort relay)
```

FTS is the on-scene hub — it has to keep working even if the backhaul to a
remote WFTAK server is down. Every personnel node also carries BLE, so a phone
can pair directly to the node someone is wearing and see the local mesh even
if the gateway or FTS is gone entirely. See
[Resilience & Failure Modes](#resilience--failure-modes) for how the tiers fit
together.

## Software components

- **Meshtastic** — the firmware running on every node (personnel and base).
  Open source, handles the LoRa mesh itself, GPS reporting, environmental
  telemetry (temperature via a BME280 or similar), and BLE pairing for
  phone-side visualization. No custom firmware needed to start.
- **MeshStick (base node)** — an off-the-shelf Elecrow USB LoRa radio
  (CH341 USB-to-SPI + SX1262) that plugs into the bridge machine. It has no
  processor of its own: **meshtasticd**, Meshtastic running natively on
  Linux, drives it and makes the host a full mesh node. The CoT bridge
  connects to meshtasticd's local TCP API, so we don't design or build a
  custom base-station board.
- **CoT (Cursor on Target)** — the XML message format TAK-family software
  (FreeTAKServer, ATAK, WinTAK) uses to represent a position/entity on the
  map. This is the common language everything downstream speaks.
- **CoT bridge** — the one piece we have to build ourselves: a small local
  service that listens to Meshtastic packets (position + telemetry) and
  re-emits them as CoT events into FreeTAKServer. Conceptually a translator
  sitting between the mesh and the TAK server, not a full application.
- **FreeTAKServer (FTS)** — the local TAK server. Open source, ingests CoT
  over a plain and an SSL port, and is the thing every visualization method
  (Webmap, ATAK, remote relay) ultimately reads from or writes to.
- **FreeTAKServer-UI / Webmap** — a browser-based dashboard and map that
  connects to FTS and renders incoming CoT events live. This is the fast way
  to confirm the whole pipeline works without needing a phone.
- **ATAK (Android Team Awareness Kit)** — the real-world client firefighters
  and command staff would actually use. Connecting one to our local FTS is
  the stretch goal once the Webmap confirms the data pipeline is solid.
- **Meshtastic app (Android/iOS)** — not part of the main pipeline at all;
  it's the standalone fallback client used in the "everything else is down"
  scenario described below, pairing directly to a node over BLE.

## Setup process, at a high level

1. **Stand up FreeTAKServer locally.** It generates its own certificates and
   opens the ports CoT traffic and the web UI use.
2. **Bring up the Webmap** and confirm it's reachable in a browser. Before any
   hardware is involved, this can be validated by sending a hand-crafted CoT
   event straight to FTS and watching it appear as a marker — proves the
   server and UI are wired correctly.
3. **Plug in the MeshStick and start meshtasticd** on the machine running
   FTS, put it on the same channel as the personnel nodes, and confirm it
   hears the mesh, then build/run the CoT bridge so live mesh telemetry starts
   flowing into FTS and showing up on the Webmap.
4. **(Stretch) Connect a real ATAK client** to the same FTS instance — either
   by importing a server-generated connection profile, or by manually adding
   the server address and importing its client certificate — so positions
   render on the actual client type this system is meant to support.

## Resilience & Failure Modes

The vehicle-mounted gateway (MeshStick + bridge machine + WiFi/cell/satcomm
backhaul) is the one non-redundant piece of the system. The MeshStick itself
is cheap and off-the-shelf; the bridge host and backhaul radio are the
expensive parts. Personnel nodes are cheap and plentiful. Everything below is
designed around that asymmetry — we don't build a second gateway, we make the
one gateway's failure survivable.

Three independent tiers, each covering a different failure:

| Tier | What it gives you | Depends on |
|---|---|---|
| 1. Local FTS + Webmap/ATAK | Full picture: all nodes, positions, temps, history | Gateway up, bridge up, FTS up |
| 2. Backhaul relay to remote WFTAK | Command post / other units see the same picture | Tier 1, plus WiFi/cell/satcomm link |
| 3. BLE direct to a personal node | "Where am I, where's my team" | Nothing but the mesh itself |

Tier 3 is the one that has to keep working when everything else is gone —
that's why it depends on nothing electronic beyond the radio someone is
already wearing.

### Failure: gateway loses the LoRa mesh (out of range, power loss, radio fault)

The mesh itself is unaffected — personnel nodes keep relaying to each other —
but nothing reaches the gateway until it's back in range or power-cycled, so
FTS stops receiving updates for that window.

- **Meshtastic's Store & Forward module**, enabled on a well-positioned node
  (or the MeshStick itself, storage permitting), buffers mesh traffic and
  replays missed history once the gateway reconnects — a temporary dropout
  becomes a delayed catch-up instead of a permanent gap.
- **We don't duplicate the gateway.** It's the one piece of hardware we've
  decided not to make redundant. Recovery here is "wait for it to reconnect,"
  not "fail over to a second unit." The one exception is a dead MeshStick:
  since it's a cheap USB stick, carrying a pre-configured spare in the
  vehicle turns a radio fault into a plug-swap.
- **Staging discipline (operational, not software):** the vehicle needs to
  stay within mesh hop range of personnel. A fully partitioned gateway is a
  total outage no software fixes — this is a procedure for whoever positions
  the vehicle, not a technical solution.

### Failure: gateway has mesh connectivity but loses backhaul (WiFi/cell/satcomm link down)

This must **not** take down on-scene visibility — it should only affect
whether a remote WFTAK server or command post sees a live copy.

- **FTS runs locally**, on or next to the vehicle. The bridge talks to it
  over the local network, never over the backhaul link, so the on-scene
  Webmap/ATAK view keeps working no matter what the backhaul is doing.
- **The bridge needs a persistent, local queue** — CoT events get written to
  local storage before/while being forwarded, and only cleared once relay to
  the remote WFTAK server is confirmed. On reconnect, the backlog drains in
  order. This turns "we were offline for 20 minutes" into "command post got a
  20-minute-delayed catch-up" instead of a silent hole in their picture.
- **When procuring the backhaul radio, buy for path diversity, not
  redundancy** — a single rugged multi-WAN unit (WiFi + dual-SIM cellular +
  satcomm failover) costs about the same as one gateway's worth of backhaul
  hardware but survives any single path going down. This is a
  hardware-selection decision, not something we build in software.
- **Heartbeat:** the bridge should emit its own periodic "gateway alive"
  signal. If it goes stale on the *remote* WFTAK map, command post knows
  immediately they're looking at a frozen picture rather than trusting stale
  positions. The same heartbeat on the *local* FTS also flags bridge crashes,
  independent of backhaul state.

### Failure: total loss of the gateway or local FTS (worst case)

If the base station itself is gone — dead MeshStick, dead bridge, dead FTS host —
Tiers 1 and 2 both go dark. Personnel still need to know where their team is.

- Every personnel node already carries a **BLE radio**, built into the
  Meshtastic-compatible chips these boards use — no added hardware cost.
  Pairing a phone directly to the node someone is wearing works independently
  of the gateway, because position/telemetry data has already propagated
  across the mesh hop-by-hop.
- The **official Meshtastic app** (Android/iOS, open source) is the fallback
  UI for this: its node list sorts by distance or hop count, and its map view
  plots every node the mesh has heard. No custom app needed for this tier.
- What this requires from us is **configuration, not development**: all
  personnel nodes need to share the same channel, and position/telemetry
  broadcast intervals need to be tuned sensibly — frequent enough to be
  useful, not so frequent it floods the mesh or drains battery.
- The BLE fallback procedure should be documented and drilled so it's a
  trained fallback personnel know cold, not something discovered mid-incident.

## References

- [FreeTAKServer](https://github.com/FreeTAKTeam/FreeTAKServer)
- [FreeTAKServer-UI](https://github.com/FreeTAKTeam/UI)
- [FreeTAKServer Installation docs](https://freetakteam.github.io/FreeTAKServer-User-Docs/Installation/mechanism/Manual/Installation/)
- [Connecting ATAK/WinTAK/iTAK clients](https://freetakteam-freetakserver.mintlify.app/guides/connecting-clients)
- [Meshtastic](https://meshtastic.org/)
- [Meshtastic Python CLI](https://meshtastic.org/docs/software/python/cli/)
- [meshtasticd: MeshStick](https://meshtastic.org/docs/meshtasticd/hardware/radios/usb/meshstick/)
