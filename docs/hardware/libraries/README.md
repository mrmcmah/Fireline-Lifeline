# Wildfire Mesh shared KiCad library

A shared symbol/footprint/3D-model library for parts used across both PCBs
(wearable-node and base-station) that aren't in KiCad's built-in libraries.
Lives at `hardware/libraries/` so both project folders can reference it with
a relative path and it survives a `git clone` on any machine with no extra
setup.

## Layout
```
hardware/libraries/
  symbols/
    E22-900M22S.kicad_sym       <- Ebyte E22-900M22S LoRa module (from SnapMagic)
  footprints/
    E22-900M22S.pretty/
      E22-900M22S.kicad_mod
  3dmodels/
    E22-900M22S.step
    ANT-916-CW-HW-SMA.stp       <- Linx/TE whip antenna, mechanical only (from Mouser CAD download)
```
Each new part goes in the same pattern: one `.kicad_sym` per part (or grouped
into a shared file later if you prefer), footprints inside a `.pretty` folder
named after the part, and 3D models in `3dmodels/`.

## Adding this library to a KiCad project

Do this once per project (wearable-node, base-station), from inside KiCad
with that project open:

**Symbols:** Preferences -> Manage Symbol Libraries -> Project Specific
Libraries tab -> click the folder-plus icon -> browse to
`hardware/libraries/symbols/E22-900M22S.kicad_sym`. Set the Nickname to
exactly `E22-900M22S` (this must match what's already baked into the
symbol's Footprint field, or the footprint link won't resolve automatically).

**Footprints:** Preferences -> Manage Footprint Libraries -> Project
Specific Libraries tab -> add -> browse to
`hardware/libraries/footprints/E22-900M22S.pretty`. Nickname it
`E22-900M22S` as well, same reason.

KiCad stores these as relative paths using `${KIPRJMOD}` (a built-in
variable meaning "this project's folder"), so as long as `libraries/` stays
one level up from each project folder (i.e. both live under `hardware/`),
this keeps working after a git clone on a different computer without
re-browsing to an absolute path.

## 3D model alignment

The `.step` model is linked into the footprint already, but SnapMagic
downloads don't always align the model to the footprint's origin/rotation
correctly. Open the footprint in the Footprint Editor and check the 3D
viewer (Alt+3); if the model is offset, rotated, or scaled wrong, right-click
the model in the 3D Settings panel and nudge the offset/rotation/scale
values there until it sits correctly on the pads.

## Mechanical-only parts (no symbol/footprint)

Some parts, like the `ANT-916-CW-HW-SMA` whip antenna, only ship a 3D model
(no `.kicad_sym`/`.kicad_mod`) because they don't mount to the board's
copper at all, they screw onto an SMA connector that's already on the PCB.
For these:

- No custom symbol needed. Use KiCad's built-in `Device:Antenna` symbol in
  the schematic and set its Value/MPN to the specific part number.
- No custom footprint needed either, since the antenna isn't soldered down.
  The 3D model instead belongs on whichever SMA/coax connector footprint
  feeds it (e.g. `Connector_Coaxial:SMA_...`), added via that footprint's
  own 3D Settings tab, so the antenna shows up in 3D/mechanical review
  attached to the connector it actually plugs into.
- The wearable-node schematic doesn't have an SMA/coax connector placed
  yet (only the bare `Device:Antenna` symbol, ref AE, with an empty
  Footprint field). Add a coax connector footprint tied to the E22-900M22S's
  ANT pin before this 3D model is useful for a mechanical/enclosure check.

## Adding more parts later

Same pattern: drop the new `.kicad_sym` in `symbols/`, the new `.pretty`
folder in `footprints/`, the 3D file in `3dmodels/`, then add each new
symbol/footprint library the same way as above (new nickname per part,
unless you want to consolidate multiple parts into one shared `.kicad_sym`
file later, which KiCad also supports).
