"""Generate the rounded outer case, its bolt-on belt clip, and the USB-C plug from the CATIA STEP sources.

Reads  Case_bottom_vert.stp / Case_top_vert.stp
Writes (each as .stp and .stl):
  Case_bottom_vert_rounded / Case_top_vert_rounded
      antennas on the lid, as in the CATIA parts
  Case_bottom_vert_rounded_side_ant / Case_top_vert_rounded_side_ant
      the same, with the lid's 19 mm antenna hole moved to the case's front
      wall (-Y, the only wall without openings); the buzzer stays in the lid
  belt_clip
      radio-style belt clip, screwed to the case floor (laid on its side for printing)
  usb_plug
      tethered press-fit plug for the USB-C opening

Changes to the CATIA parts (the lip, the lid fit and the internal slots are untouched):
  * Outer vertical corners of the case and lid filleted (VERT_R).
  * Bottom perimeter of the case filleted (BOTTOM_R) so it slides into a pocket.
  * Top perimeter of the lid filleted (LID_TOP_R).
  * The lid's buzzer pocket (12 mm, for the CMI-1295IC-0385T) goes deeper, so
    only BUZZER_SKIN of plastic covers the buzzer and the sound gets out.
  * The case lip and the lid's inner pocket get concentric fillets that follow
    the outer corners, so the lid skirt stays 1.5 mm thick and keeps its 0.2 mm fit.
  * Two countersunk M3 holes in the case floor for the belt clip. The clip is
    a separate part shaped like a radio clip: a post near the +X end, a springy
    leaf running toward -X that presses against the floor, a flared tip so a
    belt slides in, and a slotted thumb tab past the post. Fix it with 2x M3 x 8
    countersunk self-tapping screws from inside the case (heads sit flush with
    the inside of the floor), into the 2.6 mm pilot holes in the clip's post.
  * A tether hole in the -X wall next to the USB-C opening, for the plug's peg.

Printing (no part needs supports except where noted):
  * Case: floor on the bed (the floor is flat; nothing sticks out under it).
    The small holes in the walls may want supports, or print them as is.
  * Lid: top face on the bed.
  * Clip: as exported, lying on its side. Its layers then run along the leaf,
    so it bends without splitting between layers. PETG flexes more and creeps
    less than PLA.
  * Plug: as exported, flange and strap on the bed. TPU seals best, PETG works.

Run:  housing/.venv/bin/python housing/round_case.py   (needs `pip install cadquery`)
"""
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent

# ---- tunables (mm) --------------------------------------------------------
VERT_R = 4.0  # outer vertical corner radius. >4.5 cuts into the hole on +Y near -X
BOTTOM_R = 4.0  # case bottom edge radius. floor & walls are 3 mm; 4 leaves ~2.4 mm
LID_TOP_R = 3.0  # lid top edge radius. lid skirt/top are 1.5/2.8 mm, keep <= ~3

# Belt clip, on the floor (z = 0, clip below it). X runs along the clip; the
# post is at +X, the open end at -X. Mirror CLIP_DIR to flip it.
CLIP_DIR = 1  # +1: post near +X, opening toward -X. -1: the reverse
CLIP_W = 30.0  # width across Y
CLIP_T = 3.5  # leaf thickness. Thicker = stiffer grip
POST_X = (34.0, 44.0)  # post's span along X (case floor is flat to |x| = 50.5)
ROOT_GAP = 3.0  # leaf-to-floor gap at the post
CONTACT_X = -26.0  # where the leaf comes closest to the floor
CONTACT_GAP = 1.0  # gap there; a belt pushes the leaf open (preload)
TIP_X = -36.0  # end of the leaf
TIP_FLARE = 3.0  # how far the tip bends away from the floor, so the belt slides in
TAB_END_X = 56.0  # thumb tab reaches just past the case end (54.5), like a radio clip
TAB_DROP = 3.0  # tab angles away from the floor by this much at its end
TAB_SLOT = (46.5, 52.0, 18.0)  # slot in the tab: x from, x to, width in Y
CLIP_EDGE_R = 0.8  # rounding on the clip's edges
CLIP_SCREW_Y = 9.0  # the two screws sit at +-this across the post, at its middle in X
SCREW_CLEAR_D = 3.4  # through the floor
SCREW_HEAD_D = 6.4  # countersink, 90 degrees, for M3 flat heads
SCREW_PILOT_D = 2.6  # in the clip, for M3 self-tapping (4.0 for an M3 heat-set insert)

BUZZER_SKIN = 0.5  # plastic left over the buzzer (CATIA part had 1.5). 2-3 layers

# Antenna hole moved to the front wall (-Y): same size as on the lid.
SIDE_ANT_Z = 23.0  # height on the wall (wall runs z 0..46)
SIDE_HOLE_X = -37.0  # 19 mm through hole (lid's at -91.5, 14.5)

# USB-C opening on the -X wall (from the CATIA part) and the plug for it.
USB_Y = (-9.5, 2.5)
USB_Z = (19.0, 24.0)
PLUG_FIT = 0.05  # stem is this much smaller than the opening per side; 0 for tighter
PLUG_STEM_DEPTH = 2.6  # wall is 3 mm; stays short of the connector behind it
PLUG_SHELL = 0.9  # stem wall thickness (hollow like a dust plug, so it gives a little)
PLUG_FLANGE = (3.0, 1.2)  # flange overhang past the opening per side, thickness
TETHER_Y = -22.0  # tether hole on the -X wall, at the USB opening's height
TETHER_HOLE_D = 3.2
TETHER_SLACK = 1.0  # extra strap length past the opening-to-hole distance, so it isn't taut
TETHER_W, TETHER_T = 3.5, 0.8
PEG_HEAD_D = 3.9  # barb that snaps behind the 3 mm wall
PEG_SHAFT_D = 3.0

# ---- known geometry of the source parts -----------------------------------
CASE_X, CASE_Y, CASE_Z = 54.5, 33.0, 46.0  # half-extents / height of case body
WALL = 3.0
LIP_X, LIP_Y = 52.8, 31.3  # lip outer half-extents
LID_X0, LID_X1, LID_Y0, LID_Y1, LID_T = -109.0, 0.0, 0.0, 66.0, 7.0
LID_SKIRT = 1.5
LID_CEIL = 4.2  # underside of the lid top
LID_HOLE = (-91.5, 14.5, 9.5)  # x, y, r: through hole
LID_BUZZER = (-20.0, 20.0, 6.0, 5.5)  # x, y, pocket r, pocket top z (1.5 mm skin)
EPS = 0.05


def near(v, target, tol=EPS):
    return abs(v - target) < tol


def edges_where(shape, pred):
    return [e for e in shape.Edges() if pred(e)]


def is_vertical_line(e):
    p0, p1 = e.startPoint(), e.endPoint()
    return e.geomType() == "LINE" and near(p0.x, p1.x) and near(p0.y, p1.y)


def is_flat_at(e, z):
    bb = e.BoundingBox()
    return near(bb.zmin, z) and near(bb.zmax, z)


def fillet(shape, edges, r, expect):
    assert len(edges) == expect, (len(edges), expect)
    return shape.fillet(r, edges)


def cyl(r, h, base, direction):
    """Solid cylinder from `base` along `direction` (a unit axis tuple)."""
    return cq.Solid.makeCylinder(r, h, cq.Vector(*base), cq.Vector(*direction))


# ---------------------------------------------------------------------------
def build_bottom(side_antennas=False):
    s = cq.importers.importStep(str(HERE / "Case_bottom_vert.stp")).val()

    verts = edges_where(
        s,
        lambda e: is_vertical_line(e)
        and near(abs(e.Center().x), CASE_X)
        and near(abs(e.Center().y), CASE_Y),
    )
    s = fillet(s, verts, VERT_R, 4)

    # Bottom outline is now 4 lines + 4 arcs, one tangent chain.
    bottoms = edges_where(
        s,
        lambda e: is_flat_at(e, 0)
        and (
            abs(e.Center().x) > CASE_X - VERT_R - EPS
            or abs(e.Center().y) > CASE_Y - VERT_R - EPS
        ),
    )
    s = fillet(s, bottoms, BOTTOM_R, 8)

    # Lip corners: concentric with the outer corner radius.
    lips = edges_where(
        s,
        lambda e: is_vertical_line(e)
        and near(abs(e.Center().x), LIP_X)
        and near(abs(e.Center().y), LIP_Y)
        and e.Center().z > CASE_Z,
    )
    s = fillet(s, lips, VERT_R - (CASE_X - LIP_X), 4)

    for sx, sy in clip_screws():
        # From inside: countersink in the floor's top face, then clearance through.
        s = s.cut(cyl(SCREW_CLEAR_D / 2, WALL + 2, (sx, sy, -1), (0, 0, 1)))
        sink = cq.Solid.makeCone(
            SCREW_CLEAR_D / 2, SCREW_HEAD_D / 2 + 0.1, (SCREW_HEAD_D - SCREW_CLEAR_D) / 2 + 0.1,
            cq.Vector(sx, sy, WALL - (SCREW_HEAD_D - SCREW_CLEAR_D) / 2), cq.Vector(0, 0, 1),
        )
        s = s.cut(sink)
    usb_z = sum(USB_Z) / 2
    s = s.cut(cyl(TETHER_HOLE_D / 2, WALL + 2, (-CASE_X - 1, TETHER_Y, usb_z), (1, 0, 0)))
    if side_antennas:
        s = add_side_antennas(s)
    return s.clean()


def clip_screws():
    x = CLIP_DIR * sum(POST_X) / 2
    return [(x, -CLIP_SCREW_Y), (x, CLIP_SCREW_Y)]


def build_clip():
    """Radio-style belt clip, as an X-Z profile extruded across Y, in case
    coordinates: its post's top face sits against the floor at z = 0."""
    p0, p1 = POST_X
    tip_in = -CONTACT_GAP - TIP_FLARE
    root_out = -ROOT_GAP - CLIP_T
    contact_out = -CONTACT_GAP - CLIP_T
    pts = [
        (p1, 0.0),  # post's top face, against the floor
        (p0, 0.0),
        (p0, -ROOT_GAP),  # leaf inner face: post -> contact -> flared tip
        (CONTACT_X, -CONTACT_GAP),
        (TIP_X, tip_in),
        (TIP_X - 1.0, tip_in - CLIP_T * 0.75),  # tip end, slightly thinner
        (CONTACT_X, contact_out),  # leaf outer face back to the post
        (p0, root_out),
        (TAB_END_X, root_out - TAB_DROP),  # thumb tab past the post
        (TAB_END_X, -ROOT_GAP - TAB_DROP + 0.5),
        (p1, -ROOT_GAP),
    ]
    clip = (
        cq.Workplane("XZ")
        .polyline([(x * CLIP_DIR, z) for x, z in pts])
        .close()
        .extrude(CLIP_W / 2, both=True)
    )
    # Round every edge except the post's flat face against the floor.
    try:
        clip = clip.edges("not(>Z)").fillet(CLIP_EDGE_R)
    except Exception:
        print("clip: edge rounding skipped (fillet failed)")
    x0, x1, sw = TAB_SLOT
    slot = (
        cq.Workplane("XY")
        .center(CLIP_DIR * (x0 + x1) / 2, 0)
        .slot2D(sw, x1 - x0, angle=90)
        .extrude(20)
        .translate((0, 0, -15))
    )
    clip = clip.cut(slot)
    root_h = ROOT_GAP + CLIP_T
    for sx, sy in clip_screws():
        clip = clip.cut(cq.Workplane().add(cyl(SCREW_PILOT_D / 2, root_h - 1.0, (sx, sy, -(root_h - 1.0)), (0, 0, 1))))
    return clip.val()


def clip_for_printing():
    """The clip on its side: profile on the bed, so layers run along the leaf."""
    c = build_clip().rotate(cq.Vector(), cq.Vector(1, 0, 0), 90)
    bb = c.BoundingBox()
    return c.translate(cq.Vector(-bb.center.x, -bb.center.y, -bb.zmin))


def add_side_antennas(s):
    """The lid's 19 mm antenna hole, on the front wall (-Y) instead."""
    _, _, hole_r = LID_HOLE
    return s.cut(cyl(hole_r, WALL + 2, (SIDE_HOLE_X, -CASE_Y - 1, SIDE_ANT_Z), (0, 1, 0)))


# ---------------------------------------------------------------------------
def build_top(side_antennas=False):
    s = cq.importers.importStep(str(HERE / "Case_top_vert.stp")).val()
    xs, ys = (LID_X0, LID_X1), (LID_Y0, LID_Y1)

    outer = edges_where(
        s,
        lambda e: is_vertical_line(e)
        and any(near(e.Center().x, x) for x in xs)
        and any(near(e.Center().y, y) for y in ys),
    )
    s = fillet(s, outer, VERT_R, 4)

    # Inner pocket corners (concave): concentric fillet keeps the skirt 1.5 mm.
    px = (LID_X0 + LID_SKIRT, LID_X1 - LID_SKIRT)
    py = (LID_Y0 + LID_SKIRT, LID_Y1 - LID_SKIRT)
    pocket = edges_where(
        s,
        lambda e: is_vertical_line(e)
        and any(near(e.Center().x, x) for x in px)
        and any(near(e.Center().y, y) for y in py),
    )
    s = fillet(s, pocket, VERT_R - LID_SKIRT, 4)

    top = edges_where(
        s,
        lambda e: is_flat_at(e, LID_T)
        and (
            min(abs(e.Center().x - x) for x in xs) < VERT_R + EPS
            or min(abs(e.Center().y - y) for y in ys) < VERT_R + EPS
        ),
    )
    s = fillet(s, top, LID_TOP_R, 8)

    # Thinner cover over the buzzer: deepen its pocket.
    bx, by, br, top = LID_BUZZER
    s = s.cut(cyl(br, LID_T - BUZZER_SKIN - top + 0.01, (bx, by, top - 0.01), (0, 0, 1)))

    if side_antennas:
        # The antenna hole moves to the case wall: fill it in the lid.
        hx, hy, hr = LID_HOLE
        s = s.fuse(cyl(hr + 0.01, LID_T - LID_CEIL, (hx, hy, LID_CEIL), (0, 0, 1)))
    return s.clean()


# ---------------------------------------------------------------------------
def build_plug():
    """Tethered dust plug for the USB-C opening, laid out flat for printing.

    Flange and strap lie on z = 0; the stem and the peg stand up from them.
    The stem press-fits into the opening; the peg's barb snaps through the
    tether hole and holds the plug on the case.
    """
    ow, oh = USB_Y[1] - USB_Y[0], USB_Z[1] - USB_Z[0]  # 12 x 5 opening
    sw, sh = ow - 2 * PLUG_FIT, oh - 2 * PLUG_FIT
    over, ft = PLUG_FLANGE
    fw, fh = ow + 2 * over, oh + 2 * over

    flange = cq.Workplane("XY").rect(fw, fh).extrude(ft).edges("|Z").fillet(fh / 2 - 0.01)
    stem = (
        cq.Workplane("XY")
        .workplane(offset=ft - 0.01)
        .rect(sw, sh)
        .extrude(PLUG_STEM_DEPTH + 0.01)
        .edges("|Z")
        .fillet(0.5)
        .faces(">Z")
        .edges()
        .chamfer(0.3)  # lead-in
    )
    hollow = (
        cq.Workplane("XY")
        .workplane(offset=ft + 0.4)
        .rect(sw - 2 * PLUG_SHELL, sh - 2 * PLUG_SHELL)
        .extrude(PLUG_STEM_DEPTH)
    )
    plug = flange.union(stem).cut(hollow)

    # Strap from the flange's end to the peg, along +X.
    # Peg centre sits as far from the stem centre as the tether hole is from the opening.
    peg_x = abs(TETHER_Y - sum(USB_Y) / 2) + TETHER_SLACK
    strap = (
        cq.Workplane("XY")
        .center((fw / 2 - 1 + peg_x) / 2, 0)
        .rect(peg_x - fw / 2 + 1, TETHER_W)
        .extrude(TETHER_T)
    )
    pad = cq.Workplane("XY").center(peg_x, 0).circle(PEG_HEAD_D / 2 + 1).extrude(TETHER_T)
    # Peg: shaft through the wall, then a barb that tapers to its tip (prints without supports).
    shaft = cq.Workplane("XY").center(peg_x, 0).circle(PEG_SHAFT_D / 2).extrude(TETHER_T + WALL + 0.2)
    barb = (
        cq.Workplane("XY")
        .workplane(offset=TETHER_T + WALL + 0.2)
        .center(peg_x, 0)
        .circle(PEG_HEAD_D / 2)
        .workplane(offset=1.4)
        .circle(PEG_SHAFT_D / 2 - 0.4)
        .loft()
    )
    # A slit lets the barb squeeze through the hole.
    slit = (
        cq.Workplane("XY")
        .workplane(offset=TETHER_T + 1.2)
        .center(peg_x, 0)
        .rect(0.8, PEG_HEAD_D + 1)
        .extrude(WALL + 2)
    )
    peg = shaft.union(barb).cut(slit)
    return plug.union(strap).union(pad).union(peg).val()


# ---------------------------------------------------------------------------
def weld_stl(path, digits=4):
    """Drop the zero-length sliver triangles OCC leaves where fillets blend.

    Without this the mesh has a few open edges, and some slicers complain.
    """
    import numpy as np

    raw = path.read_bytes()
    n = int(np.frombuffer(raw, "<u4", 1, 80)[0])
    rec = np.frombuffer(
        raw, np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), n, 84
    )
    _, idx = np.unique(
        np.round(rec["v"].reshape(-1, 3), digits), axis=0, return_inverse=True
    )
    idx = idx.reshape(-1, 3)
    keep = (idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])
    out = rec[keep]
    path.write_bytes(raw[:80] + np.uint32(len(out)).tobytes() + out.tobytes())


def export(shape, name):
    assert shape.isValid(), f"{name}: invalid solid"
    assert len(shape.Solids()) == 1, f"{name}: {len(shape.Solids())} solids, expected 1"
    cq.exporters.export(shape, str(HERE / f"{name}.stp"), exportType="STEP")
    stl = HERE / f"{name}.stl"
    cq.exporters.export(shape, str(stl), tolerance=0.01, angularTolerance=0.1)
    weld_stl(stl)
    bb = shape.BoundingBox()
    print(
        f"{name}: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, "
        f"{shape.Volume() / 1000:.1f} cm^3"
    )


if __name__ == "__main__":
    export(build_bottom(), "Case_bottom_vert_rounded")
    export(build_top(), "Case_top_vert_rounded")
    export(build_bottom(side_antennas=True), "Case_bottom_vert_rounded_side_ant")
    export(build_top(side_antennas=True), "Case_top_vert_rounded_side_ant")
    export(clip_for_printing(), "belt_clip")
    export(build_plug(), "usb_plug")
