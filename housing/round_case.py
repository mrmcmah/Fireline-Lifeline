"""Generate the pocket/strap-friendly outer case from the CATIA STEP sources.

Reads  Case_bottom_vert.stp / Case_top_vert.stp
Writes Case_bottom_vert_rounded.{stp,stl} / Case_top_vert_rounded.{stp,stl}

Changes (all openings, the lip, the lid fit and the internal slots are untouched):
  * Outer vertical corners of the case and lid filleted (VERT_R).
  * Bottom perimeter of the case filleted (BOTTOM_R) so it slides into a pocket.
  * Top perimeter of the lid filleted (LID_TOP_R).
  * The case lip and the lid's inner pocket get concentric fillets that follow
    the outer corners, so the lid skirt stays 1.5 mm thick and keeps its 0.2 mm fit.
  * A strap loop on the case floor: a bridge with a tunnel running along Y, so a
    velcro strap wrapped around an arm (arm along the 109 mm X axis) threads through.

Run:  python housing/round_case.py   (needs `pip install cadquery`)
"""
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent

# ---- tunables (mm) --------------------------------------------------------
VERT_R = 4.0  # outer vertical corner radius. >4.5 cuts into the hole on +Y near -X
BOTTOM_R = 4.0  # case bottom edge radius. floor & walls are 3 mm; 4 leaves ~2.4 mm
LID_TOP_R = 3.0  # lid top edge radius. lid skirt/top are 1.5/2.8 mm, keep <= ~3

STRAP_W = 25.0  # velcro strap width (1"). Use 38 for 1.5" straps
STRAP_CLEAR = 3.0  # extra tunnel width beyond the strap
TUNNEL_H = 4.0  # strap thickness + clearance (velcro is ~2-3 mm)
BAR_T = 3.0  # thickness of the bar the strap passes under
POST_W = 5.0  # width of each side post
LOOP_LEN = 22.0  # loop length along Y (strap travel direction)
LOOP_R = 1.5  # fillet on the loop's outside edges
TUNNEL_EDGE_R = 1.0  # fillet on tunnel mouths so the strap doesn't chafe

# ---- known geometry of the source parts -----------------------------------
CASE_X, CASE_Y, CASE_Z = 54.5, 33.0, 46.0  # half-extents / height of case body
LIP_X, LIP_Y = 52.8, 31.3  # lip outer half-extents
LID_X0, LID_X1, LID_Y0, LID_Y1, LID_T = -109.0, 0.0, 0.0, 66.0, 7.0
LID_SKIRT = 1.5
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


# ---------------------------------------------------------------------------
def build_bottom():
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

    return s.fuse(build_strap_loop()).clean()


def build_strap_loop():
    tunnel_w = STRAP_W + STRAP_CLEAR
    w = tunnel_w + 2 * POST_W
    h = TUNNEL_H + BAR_T
    # Block hangs below the floor (z < 0), overlapping 0.01 for a clean fuse.
    block = (
        cq.Workplane("XY")
        .box(w, LOOP_LEN, h + 0.01, centered=(True, True, False))
        .translate((0, 0, -h))
        .edges("not(>Z)")  # every edge except the ones fused to the floor
        .fillet(LOOP_R)
    )
    tunnel = (
        cq.Workplane("XY")
        .box(tunnel_w, LOOP_LEN + 2, TUNNEL_H + 0.01, centered=(True, True, False))
        .translate((0, 0, -TUNNEL_H))
    )
    loop = block.cut(tunnel)
    # Round the tunnel mouths on the bar (edges along X at the tunnel ceiling).
    loop = (
        loop.edges(
            cq.selectors.BoxSelector(
                (-tunnel_w / 2 - EPS, -LOOP_LEN, -TUNNEL_H - EPS),
                (tunnel_w / 2 + EPS, LOOP_LEN, -TUNNEL_H + EPS),
            )
        )
        .edges("|X")
        .fillet(TUNNEL_EDGE_R)
    )
    return loop.val()


# ---------------------------------------------------------------------------
def build_top():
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
    return s.clean()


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
