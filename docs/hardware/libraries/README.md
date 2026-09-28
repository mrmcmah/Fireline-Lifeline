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
    BA1AAPC.kicad_sym           <- MPD BA1AAPC AA battery contact set, through-hole (from Digikey CAD download)
    1088.kicad_sym              <- Keystone 1088 AA battery holder, SMD (from Digikey CAD download)
    USB4085-GF-A_REVB.kicad_sym <- GCT USB4085-GF-A USB-C receptacle (from Digikey/SnapMagic CAD download)
    BQ25071QWDQCRQ1.kicad_sym   <- TI BQ25071QWDQCRQ1 linear battery charger (from SnapMagic CAD download)
  footprints/
    E22-900M22S.pretty/
      E22-900M22S.kicad_mod
    BA1AAPC.pretty/
      BAT_BA1AAPC.kicad_mod
    1088.pretty/
      BAT_1088.kicad_mod
    USB4085-GF-A_REVB.pretty/
      GCT_USB4085-GF-A_REVB.kicad_mod
    BQ25071QWDQCRQ1.pretty/
      SON50P200X300X80-11N.kicad_mod
  3dmodels/
    E22-900M22S.step
    ANT-916-CW-HW-SMA.stp       <- Linx/TE whip antenna, mechanical only (from Mouser CAD download)
    BA1AAPC.step
    1088.step
    USB4085-GF-A_REVB.step
    BQ25071QWDQCRQ1.step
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

Same process for `BA1AAPC`: symbol at `hardware/libraries/symbols/BA1AAPC.kicad_sym`,
footprint folder at `hardware/libraries/footprints/BA1AAPC.pretty`, nickname
both `BA1AAPC`. This part is the MPD BA1AAPC PC-mount battery contact set for
a single AA cell (two through-hole spring contacts, ref BT, pins "+"/"-"),
used for the wearable node's battery connection if you're not using a
pre-wired battery holder with pigtail leads instead.

Same process for `1088`: symbol at `hardware/libraries/symbols/1088.kicad_sym`,
footprint folder at `hardware/libraries/footprints/1088.pretty`, nickname
both `1088`. This is the Keystone 1088, an SMD equivalent to BA1AAPC, a
single-part AA cell holder with two SMD pads (ref BT, pins "P"/"N") instead
of through-hole pins. Use this instead of BA1AAPC if the design calls for
surface mount; both hold the actual AA cell mechanically (unlike bare SMD
contact springs such as MPD's BK-57, which need the enclosure itself to
retain the cell). This is the part currently in the BOM.

Same process for `USB4085-GF-A_REVB`: symbol at
`hardware/libraries/symbols/USB4085-GF-A_REVB.kicad_sym`, footprint folder at
`hardware/libraries/footprints/USB4085-GF-A_REVB.pretty`, nickname both
`USB4085-GF-A_REVB`. This is the GCT USB4085-GF-A USB-C receptacle already
in the BOM (through-hole right-angle, USB2.0-only pinout). Confirmed 16 real
signal pins (A1, A4-A9, A12, B1, B4-B9, B12) plus 4 shield pins (S1-S4), no
SuperSpeed pairs, matching the earlier decision to treat this as equivalent
to KiCad's built-in `Connector:USB_C_Receptacle_USB2.0` symbol; this custom
symbol/footprint from the manufacturer's own CAD download is more accurate
than that generic placeholder, so prefer this one on the schematic.

Same process for `BQ25071QWDQCRQ1`: symbol at
`hardware/libraries/symbols/BQ25071QWDQCRQ1.kicad_sym`, footprint folder at
`hardware/libraries/footprints/BQ25071QWDQCRQ1.pretty`, nickname both
`BQ25071QWDQCRQ1`. This is the TI BQ25071QWDQCRQ1, a linear Li-ion/LiPo
battery charger in a VSON/SON-11 package (ref IC, pins IN/ISET/GND/LDO/TS on
one side, OUT/GND/~{CHG}/EN/BAT on the other, plus an EPAD thermal pad).

**Heads up — this may not match the part in the BOM.** The BOM's charger row
currently specifies **BQ25171QWDRCRQ1** (the BQ25171-Q1, TI's *automotive-grade*
part, chosen earlier in this project specifically to replace an original
BQ25071 selection). What you just downloaded, **BQ25071QWDQCRQ1**, is the
plain (non-automotive) **BQ25071-Q1** — a different, older part number, not
just a revision of the same one. Both are single-cell linear chargers with
similar pinouts, but they're not drop-in identical (different qualification
grade, and TI's site lists them as separate products with their own
datasheets/electrical specs). This library entry has been added as-is since
that's what you downloaded, but before using it on the schematic, confirm
whether you meant to go back to the plain BQ25071 (and want the BOM updated
to match), or actually wanted the BQ25171-Q1 that's currently in the BOM, in
which case download that part's CAD files instead.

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
