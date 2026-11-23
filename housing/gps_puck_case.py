"""USB GNSS puck case: SparkFun MAX-M10S breakout + FT232RL USB-serial + Proxicast puck.

Parts held:
  * SparkFun GNSS Receiver Breakout MAX-M10S (GPS-18037): 38.1 x 30.48 mm,
    4x 3.302 mm holes at +-16.51/+-12.70, edge-launch SMA jack on +X.
    Dimensions match hardware/libraries/footprints/GPS-18037.pretty.
  * Common red FT232RL "FTDI basic" board, Mini-USB: ~36 x 18 x 1.6 mm, no
    mounting holes. Mini-USB on one short edge, 6-pin right-angle header on the other.
  * Proxicast ANT-190-010 GPS puck: 50 mm dia x 19 mm tall, 12 mm threaded stud
    20 mm long through a 1/2" hole with nut and spring washer, 1 m RG174 to SMA male.

Layout (top view, +X right):
  * FTDI sits in a snap-in cradle against the -X wall; its Mini-USB is exposed
    through that wall.
  * GPS board on 4 screw standoffs (M3 x 6 self-tapping) on the +Y side, SMA facing +X.
  * The puck screws through the lid over the +X end; the coax runs down the stud
    and the slack coils in the open bay above the boards.
  * The lid fixes with 4x M3 x 10 countersunk self-tapping screws into corner bosses.

Writes gps_puck_case_base.{stp,stl} and gps_puck_case_lid.{stp,stl}.
Run:  python housing/gps_puck_case.py [--preview]   (needs `pip install cadquery`)
"""
import sys
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent

# ---- enclosure (mm) -------------------------------------------------------
IN_X, IN_Y = 92.0, 66.0  # interior footprint
IN_H = 36.0  # floor top (z=0) to rim
WALL = 2.5
FLOOR = 2.5
LID_T = 3.0
VERT_R = 5.0  # outer vertical corner fillet
BOTTOM_R = 3.0  # base bottom edge fillet
LID_TOP_R = 2.0  # lid top edge fillet

BOSS_D = 7.0  # lid screw bosses in the inner corners
BOSS_INSET = 2.5  # boss centre distance from each inner wall
SCREW_PILOT = 2.5  # M3 self-tapping pilot (use 4.0 for M3 heat-set inserts)
SCREW_CLEAR = 3.4
CSK_D = 6.4  # M3 countersunk head
LIP_H, LIP_T, LIP_GAP = 2.0, 1.6, 0.25  # locating lip under the lid

# ---- GPS-18037 ------------------------------------------------------------
GPS_W, GPS_H, GPS_T = 38.1, 30.48, 1.6
GPS_HOLES = [(sx * 16.51, sy * 12.70) for sx in (-1, 1) for sy in (-1, 1)]
GPS_C = (-20.45, 12.75)  # board centre in case XY
STANDOFF_H, STANDOFF_D, STANDOFF_PILOT = 4.0, 6.5, 2.5

# ---- FT232RL board --------------------------------------------------------
FT_L, FT_W, FT_T = 36.0, 18.0, 1.6
FT_CLEAR = 0.25  # pocket clearance around the PCB
FT_Y = -17.0  # board centre Y
FT_X0 = -IN_X / 2 + 0.5  # USB-end edge of the PCB, 0.5 mm off the wall
FT_RAIL_H = 3.0  # PCB underside height (clears bottom-side parts)
FT_LEDGE = 1.5  # support ledge width under each long edge
FT_FRAME_T = 1.2  # cradle side wall thickness (thin so the snaps flex)
FT_SNAP = 0.8  # snap lip depth from the cradle wall (overlaps the PCB by this - FT_CLEAR)
USB_W, USB_H = 7.7, 3.9  # Mini-USB receptacle
USB_CUT = (9.0, 5.8)  # opening through the wall
USB_RECESS = (12.5, 9.5, 1.0)  # outside counterbore for the plug overmold

# ---- antenna --------------------------------------------------------------
ANT_C = (20.0, 0.0)  # stud centre on the lid
ANT_HOLE = 12.6  # 12 mm stud
ANT_D, ANT_TALL, ANT_FLANGE_H = 50.0, 19.0, 5.0
ANT_STUD_L, ANT_NUT_D, ANT_NUT_H = 20.0, 22.0, 5.0

OUT_X, OUT_Y = IN_X + 2 * WALL, IN_Y + 2 * WALL
BOSS_PTS = [
    (sx * (IN_X / 2 - BOSS_INSET), sy * (IN_Y / 2 - BOSS_INSET))
    for sx in (-1, 1)
    for sy in (-1, 1)
]
FT_PCB_Z = FT_RAIL_H  # underside
FT_TOP_Z = FT_RAIL_H + FT_T
FT_CX = FT_X0 + FT_L / 2
USB_Z = FT_TOP_Z + USB_H / 2


def box(x0, x1, y0, y1, z0, z1):
    return (
        cq.Workplane("XY")
        .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
        .translate((x0, y0, z0))
    )


def cyl(x, y, d, z0, z1):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0)


# ---------------------------------------------------------------------------
def build_base():
    shell = (
        cq.Workplane("XY")
        .box(OUT_X, OUT_Y, FLOOR + IN_H, centered=(True, True, False))
        .translate((0, 0, -FLOOR))
        .edges("|Z")
        .fillet(VERT_R)
        .faces("<Z")
        .edges()
        .fillet(BOTTOM_R)
    )
    shell = shell.cut(
        cq.Workplane("XY").box(IN_X, IN_Y, IN_H + 1, centered=(True, True, False))
    )

    # Corner bosses for the lid screws, merged into the walls.
    for x, y in BOSS_PTS:
        shell = shell.union(cyl(x, y, BOSS_D, 0, IN_H))
        # Fill the corner pocket between the boss and the walls.
        sx, sy = (1 if x > 0 else -1), (1 if y > 0 else -1)
        shell = shell.union(
            box(
                min(x, sx * IN_X / 2), max(x, sx * IN_X / 2),
                min(y, sy * IN_Y / 2), max(y, sy * IN_Y / 2), 0, IN_H,
            )
        )
        shell = shell.cut(cyl(x, y, SCREW_PILOT, IN_H - 12, IN_H + 1))

    # GPS standoffs.
    gx, gy = GPS_C
    for hx, hy in GPS_HOLES:
        shell = shell.union(cyl(gx + hx, gy + hy, STANDOFF_D, -0.01, STANDOFF_H))
        shell = shell.cut(cyl(gx + hx, gy + hy, STANDOFF_PILOT, STANDOFF_H - 5.5, STANDOFF_H + 1))

    shell = shell.union(build_ftdi_cradle())

    # Mini-USB opening through the -X wall plus an outside counterbore so the
    # plug's overmold can seat fully.
    cw, ch = USB_CUT
    shell = shell.cut(
        box(-OUT_X / 2 - 1, -IN_X / 2 + 0.01, FT_Y - cw / 2, FT_Y + cw / 2,
            USB_Z - ch / 2, USB_Z + ch / 2)
    )
    rw, rh, rd = USB_RECESS
    shell = shell.cut(
        box(-OUT_X / 2 - 1, -OUT_X / 2 + rd, FT_Y - rw / 2, FT_Y + rw / 2,
            USB_Z - rh / 2, USB_Z + rh / 2)
        .edges("|X")
        .fillet(1.0)
    )
    return shell.val().clean()


def build_ftdi_cradle():
    y0 = FT_Y - FT_W / 2 - FT_CLEAR
    y1 = FT_Y + FT_W / 2 + FT_CLEAR
    x0 = -IN_X / 2 - 0.01
    x1 = FT_X0 + FT_L + FT_CLEAR
    frame_top = FT_TOP_Z + 1.4
    c = cq.Workplane("XY")
    # Side walls (thin, so the snap lips flex when the board is pressed in).
    for ya, yb in ((y0 - FT_FRAME_T, y0), (y1, y1 + FT_FRAME_T)):
        c = c.union(box(x0, x1 + FT_FRAME_T, ya, yb, -0.01, frame_top))
    # Support ledges under the long edges.
    for ya, yb in ((y0, y0 + FT_LEDGE), (y1 - FT_LEDGE, y1)):
        c = c.union(box(x0, x1, ya, yb, -0.01, FT_PCB_Z))
    # Ledge under the USB end, where the plug pushes.
    c = c.union(box(x0, FT_X0 + 4, y0, y1, -0.01, FT_PCB_Z))
    # End stop: takes the plug-insertion force. Stays below the PCB top so it
    # clears the right-angle header pins.
    c = c.union(box(x1, x1 + FT_FRAME_T, y0 - FT_FRAME_T, y1 + FT_FRAME_T, -0.01, FT_TOP_Z - 0.2))
    # Snap lips: 45 deg lead-in on top, flat catch just above the PCB.
    for side, yw in ((-1, y0), (1, y1)):
        for xm in (FT_X0 + 9, FT_X0 + FT_L - 9):
            prof = (
                cq.Workplane("YZ")
                .workplane(offset=xm - 3)
                .polyline([
                    (yw, FT_TOP_Z + 0.1),
                    (yw - side * FT_SNAP, FT_TOP_Z + 0.1),
                    (yw, FT_TOP_Z + 0.1 + FT_SNAP * 1.6),
                ])
                .close()
                .extrude(6)
            )
            c = c.union(prof)
    return c


# ---------------------------------------------------------------------------
def build_lid():
    lid = (
        cq.Workplane("XY")
        .box(OUT_X, OUT_Y, LID_T, centered=(True, True, False))
        .translate((0, 0, IN_H))
        .edges("|Z")
        .fillet(VERT_R)
        .faces(">Z")
        .edges()
        .fillet(LID_TOP_R)
    )
    # Locating lip that drops just inside the walls, cut back around the bosses.
    ox, oy = IN_X / 2 - LIP_GAP, IN_Y / 2 - LIP_GAP
    lip = box(-ox, ox, -oy, oy, IN_H - LIP_H, IN_H + 0.01).cut(
        box(-ox + LIP_T, ox - LIP_T, -oy + LIP_T, oy - LIP_T, IN_H - LIP_H - 1, IN_H + 1)
    )
    for x, y in BOSS_PTS:
        lip = lip.cut(cyl(x, y, BOSS_D + 2 * 1.0, IN_H - LIP_H - 1, IN_H + 1))
        sx, sy = (1 if x > 0 else -1), (1 if y > 0 else -1)
        lip = lip.cut(
            box(min(x, sx * IN_X), max(x, sx * IN_X), min(y, sy * IN_Y), max(y, sy * IN_Y),
                IN_H - LIP_H - 1, IN_H + 1)
        )
    lid = lid.union(lip)

    top = IN_H + LID_T
    for x, y in BOSS_PTS:
        lid = lid.cut(cyl(x, y, SCREW_CLEAR, IN_H - 1, top + 1))
        lid = lid.cut(
            cq.Solid.makeCone(0, CSK_D / 2 + 0.01, CSK_D / 2 + 0.01,
                              cq.Vector(x, y, top - CSK_D / 2), cq.Vector(0, 0, 1))
        )
    lid = lid.cut(cyl(*ANT_C, ANT_HOLE, IN_H - LIP_H - 1, top + 1))
    return lid.val().clean()


# ---------------------------------------------------------------------------
def stand_ins():
    """Rough models of the boards and antenna, for fit checks and renders only."""
    gx, gy = GPS_C
    gps = box(gx - GPS_W / 2, gx + GPS_W / 2, gy - GPS_H / 2, gy + GPS_H / 2,
              STANDOFF_H, STANDOFF_H + GPS_T)
    gps = gps.union(box(gx - 4.85, gx + 4.85, gy - 5.05, gy + 5.05,
                        STANDOFF_H + GPS_T, STANDOFF_H + GPS_T + 2.4))
    sma_z = STANDOFF_H + GPS_T / 2
    sma = (cq.Workplane("YZ").workplane(offset=gx + GPS_W / 2).center(gy, sma_z)
           .circle(3.2).extrude(6.9))
    plug = (cq.Workplane("YZ").workplane(offset=gx + GPS_W / 2 + 6.9).center(gy, sma_z)
            .circle(4.2).extrude(22))  # SMA male + crimp + heat shrink
    ft = box(FT_X0, FT_X0 + FT_L, FT_Y - FT_W / 2, FT_Y + FT_W / 2, FT_PCB_Z, FT_TOP_Z)
    usb = box(FT_X0 - 0.5, FT_X0 + 9.2, FT_Y - USB_W / 2, FT_Y + USB_W / 2,
              FT_TOP_Z, FT_TOP_Z + USB_H)
    hdr = box(FT_X0 + FT_L - 2.5, FT_X0 + FT_L + 8, FT_Y - 7.6, FT_Y + 7.6,
              FT_TOP_Z, FT_TOP_Z + 2.5)
    dupont = box(FT_X0 + FT_L + 2, FT_X0 + FT_L + 16, FT_Y - 7.6, FT_Y + 7.6,
                 FT_TOP_Z, FT_TOP_Z + 2.6)
    jumper = box(FT_X0 + FT_L - 7, FT_X0 + FT_L - 4.5, FT_Y - 3.8, FT_Y + 3.8,
                 FT_TOP_Z, FT_TOP_Z + 8.5)
    ax, ay = ANT_C
    top = IN_H + LID_T
    puck = (cyl(ax, ay, ANT_D, top, top + ANT_FLANGE_H)
            .union(cyl(ax, ay, ANT_D - 2.6, top + ANT_FLANGE_H, top + ANT_TALL - 3))
            .union(cyl(ax, ay, ANT_D - 14, top + ANT_TALL - 3, top + ANT_TALL)))
    stud = cyl(ax, ay, 12, top - ANT_STUD_L, top)
    nut = cyl(ax, ay, ANT_NUT_D, IN_H - ANT_NUT_H, IN_H)
    return {
        "gps": gps.union(sma), "sma_plug": plug, "ftdi": ft.union(usb).union(hdr).union(jumper),
        "dupont": dupont, "puck": puck, "stud": stud.union(nut),
    }


def export(shape, name):
    assert shape.isValid(), f"{name}: invalid solid"
    cq.exporters.export(shape, str(HERE / f"{name}.stp"), exportType="STEP")
    stl = HERE / f"{name}.stl"
    cq.exporters.export(shape, str(stl), tolerance=0.01, angularTolerance=0.1)
    weld_stl(stl)
    bb = shape.BoundingBox()
    print(f"{name}: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, "
          f"{shape.Volume() / 1000:.1f} cm^3")


def weld_stl(path, digits=4):
    """Drop the zero-length sliver triangles OCC leaves where fillets blend."""
    import numpy as np

    raw = path.read_bytes()
    n = int(np.frombuffer(raw, "<u4", 1, 80)[0])
    rec = np.frombuffer(
        raw, np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), n, 84
    )
    _, idx = np.unique(np.round(rec["v"].reshape(-1, 3), digits), axis=0, return_inverse=True)
    idx = idx.reshape(-1, 3)
    keep = (idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])
    out = rec[keep]
    path.write_bytes(raw[:80] + np.uint32(len(out)).tobytes() + out.tobytes())


if __name__ == "__main__":
    base, lid = build_base(), build_lid()
    export(base, "gps_puck_case_base")
    export(lid, "gps_puck_case_lid")
    if "--preview" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--preview") + 1])
        out.mkdir(parents=True, exist_ok=True)
        for k, v in stand_ins().items():
            cq.exporters.export(v.val(), str(out / f"{k}.stl"), tolerance=0.02, angularTolerance=0.2)
