import cadquery as cq

# All dimensions in mm, in the footprint's own coordinate frame:
#   X = EagleX - 19.05
#   Y = 15.24 - EagleY
#   Z = 0 at the top copper/pad plane; PCB body hangs below (-Z), populated
#       parts rise above it (+Z).
#
# IMPORTANT: KiCad flips the Y axis when it places a linked custom 3D model
# onto a footprint (offset/rotation all zero) -- confirmed by round-tripping
# this exact file through `kicad-cli pcb export step` and comparing the
# resulting hole centers against the raw model: every hole came back at
# (x, -y) instead of (x, y). So this script builds everything pre-mirrored
# in Y; KiCad's own flip on import cancels it back out, landing the holes on
# the real pads. (Vendor STEP models rarely show this because they're often
# Y-symmetric enough to hide it -- our asymmetric J1(6-pin)/J3(4-pin) headers
# made it obvious.)
def ky(y):
    return -y

BOARD_W, BOARD_H, BOARD_T = 38.1, 30.48, 1.6
HALF_W, HALF_H = BOARD_W / 2, BOARD_H / 2

MOUNT_HOLE_D = 3.302
mount_holes = [(16.51, ky(12.70)), (-16.51, ky(12.70)), (-16.51, ky(-12.70)), (16.51, ky(-12.70))]

PIN_HOLE_D = 1.016
pin_holes = [
    (3.81, ky(-13.97)), (1.27, ky(-13.97)), (-1.27, ky(-13.97)), (-3.81, ky(-13.97)),         # J3
    (-2.54, ky(13.97)), (0, ky(13.97)), (2.54, ky(13.97)), (5.08, ky(13.97)), (7.62, ky(13.97)), (10.16, ky(13.97)),  # J1
    (-17.78, ky(-8.89)), (-17.78, ky(-6.35)), (-17.78, ky(-3.81)), (-17.78, ky(-1.27)),        # J5
    (-17.78, ky(1.27)), (-17.78, ky(3.81)), (-17.78, ky(6.35)), (-17.78, ky(8.89)),           # J5 (cont.)
]

board = (
    cq.Workplane("XY")
    .box(BOARD_W, BOARD_H, BOARD_T, centered=(True, True, False))
    .translate((0, 0, -BOARD_T))
)
for (hx, hy) in mount_holes:
    board = board.cut(
        cq.Workplane("XY").workplane(offset=-BOARD_T).moveTo(hx, hy)
        .circle(MOUNT_HOLE_D / 2).extrude(BOARD_T)
    )
for (hx, hy) in pin_holes:
    board = board.cut(
        cq.Workplane("XY").workplane(offset=-BOARD_T).moveTo(hx, hy)
        .circle(PIN_HOLE_D / 2).extrude(BOARD_T)
    )

MODULE_W, MODULE_H, MODULE_T = 9.70, 10.10, 2.4
module = cq.Workplane("XY").box(MODULE_W, MODULE_H, MODULE_T, centered=(True, True, False))

SMA_BODY_LEN = 6.9
SMA_BODY_DIA = 6.35
sma = (
    cq.Workplane("YZ")
    .workplane(offset=HALF_W)
    .moveTo(0, -BOARD_T / 2)
    .circle(SMA_BODY_DIA / 2)
    .extrude(SMA_BODY_LEN)
)

QWIIC_L, QWIIC_W, QWIIC_T = 6.5, 3.1, 2.5
def qwiic_at(x, y):
    return cq.Workplane("XY").center(x, y).box(QWIIC_L, QWIIC_W, QWIIC_T, centered=(True, True, False))
qwiic_j2 = qwiic_at(-8.89, ky(10.16))
qwiic_j4 = qwiic_at(-8.89, ky(-10.16))

assy = cq.Assembly()
assy.add(board, name="pcb", color=cq.Color(0.10, 0.35, 0.12, 1.0))
assy.add(module, name="max_m10s_module", color=cq.Color(0.55, 0.55, 0.58, 1.0))
assy.add(sma, name="sma_connector", color=cq.Color(0.80, 0.75, 0.35, 1.0))
assy.add(qwiic_j2, name="qwiic_j2", color=cq.Color(0.12, 0.12, 0.12, 1.0))
assy.add(qwiic_j4, name="qwiic_j4", color=cq.Color(0.12, 0.12, 0.12, 1.0))

out = "/tmp/claude-0/step_model_v2/GPS-18037.step"
assy.save(out, exportType="STEP")
print("wrote", out)
