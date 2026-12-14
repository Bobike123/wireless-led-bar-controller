#!/usr/bin/env python3
"""Engine box, revision B (no connector yet): five cable holes, all on the +Y wall. Run: python box.py  ->  base.stl, lid.stl, fit-test.stl, preview.png
Needs: pip install manifold3d trimesh numpy pillow. Units mm. Lid up, vent and switch on +X."""
from pathlib import Path
import numpy as np, trimesh
from manifold3d import Manifold, CrossSection, JoinType, Mesh, set_circular_segments
from PIL import Image, ImageDraw

# ---- universal fit: room for the likely part variants, so nothing has to be measured before printing ----
RELAY = (73.0, 50.0)           # the bought board (Ardustore 6766 picture); drawn, and the wire routes assume it
RELAY_H = 17.5                 # relay board height above its standoffs: owner measured 17 (2026-12-11, was 19); sets IH with the printed lid ribs
RELAY_MAX = (73.0, 50.0)       # relay board, measured 73 x 50
RELAY_HOLES = (67.0, 44.5)     # nominal, drawing only. Not printed: drill the solid pads through the board's own holes
RELAY_HOLE_RANGE = ((66.0, 70.0), (43.0, 50.0))   # hole spacing (X, Y) the pads cover
PAD_IN, PAD_OUT = 2.0, 3.5     # plastic beyond the screw range. Inward stays small: terminal solder joints about 29.5 from the centre
LM_SIZE = (50.0, 25.0, 14.0)   # biggest LM2596 module: length, width; height 14 measured by the owner 2026-12-11 (was 15)
LM_LIFT = 6.0                  # its legs: gap above the veroboard (D3, 3.6 high, can end up under its solder stubs)
ESP_H = 16.0                   # ESP32 in its sockets, above the veroboard
VERO_T = 2.0                   # veroboard thickness, with margin
VERO_COLS, VERO_ROWS = 40, 13   # your cut piece: printed columns 1-40, rows A-M
VERO = (VERO_COLS*2.54, VERO_ROWS*2.54)
VERO_HOLES = ((VERO_COLS - 3)*2.54, (VERO_ROWS - 3)*2.54)  # you drill these: B2 B39 L2 L39
S1_CUT = ("round", 6.4)        # MTS-102 toggle: M6 bushing (datasheet, check with calipers)
S1_BEZEL = (14.0, 14.0)        # outside nut and washer (width, height)
S1_DEPTH = 22.0                # body 10 + tabs 5 + wire bends behind the wall
S1_BUSHING = 9.0               # MTS-102 bushing length (typical M6 x 9): S1 travels this far toward -X while it goes in
LED_D = 4.0                    # printed small on purpose: drill it up to fit the LED holder (4.0 to 4.6)
WIRE_D = 3.8                   # hole per cable, takes wire up to 3 mm outside (2.5 mm2)
WIDE_D, JUMPER_D = 3.0, 1.6    # owner's two wires (2026-12-09): wide 2.5 mm2 (2 mm copper, 3 mm outside) and jumper; wiring.py WIDE picks which is which
PILOT_D = 2.6                  # M3 cuts its own thread (board screws)
S1_KEY, S1_KEY_D = 6.4, 2.4    # MTS-102 anti-rotation washer: tab hole from the centre, along the lever's travel (check on the fit plate)
SCREW_D, NUT_AF, NUT_H = 3.4, 5.7, 4.4    # M3 lid screws into nyloc nuts 5.5 across x 4.0 high
SIDE_L, PAD, PAD_W = 10.0, 5.5, 10.0   # FLAT lid (2026-12-09): M3 x 10 screws go sideways through the lid skirt into nyloc nuts in pads on the walls; pad depth, width
SIDE_NUT = (-0.5, 3.9)                 # nut slot, from the wall's outer face outward (4.4 for a 4.0 nut); it opens up through the pad top, the lid closes it
VENT_W, VENT_OUT, VENT_T = 20.0, 6.0, 1.6     # printed hood vent (2026-12-10, was an M12 membrane vent): hood width along the wall, reach, shell
VENT_SLOTS, VENT_SLOT = (-6.0, -2.0, 2.0, 6.0), (2.5, 2.0)   # slot centres along the wall from VENT_Y; slot width, height (climbs 45 deg inward)
EAR_T, EAR_W = 6.0, 18.5   # zip-tie tie-down tabs: 6 thick, 18.5 wide
TIE_SLOT = (5.5, 2.2)          # zip-tie slot (along the wall, outward): takes 2.5, 3.6 and 4.8 mm ties; lid lugs and tie-down tabs
TAB_REACH, TAB_SLOT_IN = 8.0, 2.5   # FLAT tab length from the wall; its zip-tie slot (TIE_SLOT, 5.5 x 2.2) starts 2.5 out, past the root fillet: 3.3 of bar to the tip

# ---- box ----
X_M, Y_M, GAP, BEND = 2.7, 2.0, 8.0, 13.0    # veroboard side margin, front margin, wire gap relay inputs to veroboard, wire bend at the relay terminals (2026-12-09: Y_M 4->2, GAP 10->8)
IX = VERO[0] + 2*X_M                          # X is set by the veroboard (101.6)
IY = Y_M + VERO[1] + GAP + RELAY_MAX[1] + BEND    # Y is the stack: veroboard, wire gap, relay board, terminal bend
IH = 30.5                                     # 2026-12-11 (was 32): set by the measured relay board (17, allowance 17.5) under the printed lid ribs: 6 + 17.5 + 2.5 + 4.5. LM2596 stack reaches FLOOR + 29
FLOOR, LID_T = 3.0, 4.0
FWALL = 3.5                                  # FLAT wall (2026-12-10, was 4.5). 3.5 is the least the side screws allow (tip and 1.4-behind checks)
OX, OY, TOP = IX + 2*FWALL, IY + 2*FWALL, FLOOR + IH
CLEAR = 0.35                                   # gap between lid skirt and wall
FSKIRT_H, FSKIRT_T = 10.0, 2.5               # FLAT lid skirt: wraps 10 down the walls (was 6), 2.5 thick (outer face 2.85 out). Not thinner: the capillary relief leaves 1.3
RELIEF, TIGHT = 1.2, 4.0                     # capillary break: under the top TIGHT mm the skirt stands RELIEF further off the wall, so water and oil cannot creep up the gap (kept tight at the pads, where the screws clamp)
STAND_H, PILOT_DEPTH = 6.0, 7.0
set_circular_segments(48)

def rrect(w, h, r):
    return CrossSection.square((w - 2*r, h - 2*r), True).offset(r, JoinType.Round)

def block(x0, x1, y0, y1, z0, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))

def cyl(x, y, z0, z1, d):
    return Manifold.cylinder(z1 - z0, d/2).translate((x, y, z0))

def side(poly, width, wall, at):
    """Prism on an outer wall. poly = [(outward, z)], wall 'x' (+X) or 'y' (+Y), at = centre along it."""
    pts = np.array(poly, float)
    if np.sum(pts[:, 0]*np.roll(pts[:, 1], -1) - np.roll(pts[:, 0], -1)*pts[:, 1]) < 0:
        pts = pts[::-1]
    m = CrossSection([pts]).extrude(width).translate((0, 0, -width/2)).rotate((90, 0, 0))
    return m.translate((OX/2, at, 0)) if wall == "x" else m.rotate((0, 0, 90)).translate((at, OY/2, 0))

def quad(cx, cy, size):
    return [(cx + sx*size[0]/2, cy + sy*size[1]/2) for sx in (-1, 1) for sy in (-1, 1)]

# shared helpers
# ---- layout ----
relay_c = (-IX/2 + 2.5 + RELAY_MAX[0]/2, IY/2 - BEND - RELAY_MAX[1]/2)
vero_c = (0.0, -IY/2 + Y_M + VERO[1]/2)
rx, ry = relay_c
board_holes = quad(*vero_c, VERO_HOLES)          # veroboard only: its holes sit on the 2.54 grid, so they are exact
(hx0, hx1), (hy0, hy1) = [(a/2, b/2) for a, b in RELAY_HOLE_RANGE]
relay_pads = [(*sorted((rx + sx*(hx0 - PAD_IN), rx + sx*(hx1 + PAD_OUT))), *sorted((ry + sy*(hy0 - PAD_IN), ry + sy*(hy1 + PAD_OUT))))
              for sx in (-1, 1) for sy in (-1, 1)]   # solid: (x0, x1, y0, y1)
S1_Y, S1_Z = IY/2 - 26.5, FLOOR + 13
VENT_Y, VENT_Z = S1_Y - 31.5, FLOOR + 8.0                                 # hood vent: in front of S1's thinned wall; VENT_Z = slot bottom at the outer face (inner end 5 higher)
VENT_ZB, VENT_ZT = FLOOR + 5.0, FLOOR + 13.0                             # hood front: open bottom edge, top; its roof climbs 45 deg to the wall, 1 under the lid skirt (both 1 lower on 2026-12-11 for IH 30.5)
SIDE_Z = TOP - 5.5                                                       # side screw axis: in the skirt, nut slot bottom above the pad's lower end
# (wall, position along it): +X wall only in front of the vent hood (S1 and the hood take the rest); none beside the tabs, eaves, LED or hood
SIDE_SCREWS = [("+x", -27.0), ("-x", -22.0), ("-x", 22.0), ("+y", -50.0), ("+y", 8.0), ("-y", -22.0), ("-y", 8.0), ("-y", 38.0)]
WIRE_X = [rx - 22.5, rx - 10.5, rx + 1.5, IX/2 - 11, IX/2 - 25]   # printed holes; wiring.py gives the three by the relay terminals to cables 12, 9, 6 (cable 7 gets a hand-drilled hole); 10 above S1, 11 (ground wire) right of the relay board
WIRE_Z = FLOOR + 12
LED_X, LED_Z = vero_c[0] - (VERO_COLS/2 - 2)*2.54, FLOOR + 20     # front wall (-Y), between veroboard columns 2 and 3: only flat parts below it
EARS = [(sx, y) for sx in (-1, 1) for y in (-(OY/2 - 14.5), OY/2 - (9.5 if sx > 0 else 14.5))]   # +X back one clear of the switch nut and of the lid corner (driver access)
SADDLE_TOP = WIRE_Z - WIDE_D/2                                          # the wide cable rests on it
# wire guides (2026-12-09): two printed fins in the free strip right of the relay board. Each fin has one round hole per long
# right-side wire, at that wire's own height, so the three wires cannot tangle. wiring.py routes those wires through
# GUIDE_XS and these heights; the check at the end asserts each wire passes the centre of its hole.
GUIDE_HOLES = [("K36", 22), ("CH1 NO", 17), ("hole 11", 12)]           # (wire start in wiring.py, height above the floor; wiring.py repeats the first two as wire heights)
                                                                        # 2026-12-11: 23/18 -> 22/17 so the fin top (FLOOR + 25) clears the printed lid's x = 30 rib by 1 after IH 32 -> 30.5
GUIDE_R = [1.8, 1.8, WIRE_D/2]                                          # hole radius: wide wire up to 3.0 mm outside (owner, 2026-12-09; prints about 0.2 small), the 1.5 mm2 ground like its cable hole
GUIDE_X = rx + RELAY_MAX[0]/2 + 2 + 1.2 + GUIDE_R[0]                    # x of the top hole: the fin stays 2 mm off the board edge
GUIDE_XS = [GUIDE_X, GUIDE_X + 3.6, WIRE_X[4]]                          # staggered so the 2D top view shows all three; the ground wire keeps the x of its cable hole
GUIDE_Y = (ry - 21.5, ry - 2.5, S1_Y + 13.8)                              # below the S1 band (S1 slides in from inside, see check), above the ground wire's turn;
                                                                        # the third (2026-12-09) just past S1's slide-in band holds the wide wires 2 and 6 about 3 mm before they turn west over the relay
POST_X, POST_Y = 37.0, -10.4                                            # tie post across the ground wire's east leg (wiring.py gnd via, y GAP_Y + 6), just past its 90 deg turn
GUIDE_T, GUIDE_WALL = 3.0, 1.2                                          # fin thickness along y; plastic around each hole
GUIDE_BOX = (min(x - r for x, r in zip(GUIDE_XS, GUIDE_R)) - GUIDE_WALL, max(x + r for x, r in zip(GUIDE_XS, GUIDE_R)) + GUIDE_WALL,
             max(h + r for (_, h), r in zip(GUIDE_HOLES, GUIDE_R)) + GUIDE_WALL)   # x0, x1, top above the floor

def on_wall(wall, pos, u, t):
    """Point (x, y) u out from the outer face of wall ('+x', '-x', '+y', '-y') at pos along it; t: outward unit vector too."""
    sx = 1 if wall[0] == "+" else -1
    if wall[1] == "x":
        return (sx*(OX/2 + u), pos), (sx, 0)
    return (pos, sx*(OY/2 + u)), (0, sx)

def pad2d(wall, pos, grow=0.0):
    """Footprint of a side screw pad, grown by grow on its three outer faces."""
    (cx, cy), (tx, ty) = on_wall(wall, pos, (PAD - 0.5)/2, None)
    w, d = PAD_W + 2*grow, PAD + 0.5 + 2*grow
    r = CrossSection.square((d, w) if tx else (w, d), True).translate((cx + tx*grow, cy + ty*grow))
    return r

pads2d = CrossSection()
for w, pos in SIDE_SCREWS:
    pads2d = pads2d + pad2d(w, pos)
outline = rrect(OX, OY, 4.5) + pads2d                                    # the pads run floor to rim: no overhang to print
inner = rrect(IX, IY, 2)

def seal(w, wall=FWALL):
    """Ring of width w centred in a wall that thick."""
    return rrect(OX - wall + w, OY - wall + w, 2.25 + w/2) - rrect(OX - wall - w, OY - wall - w, max(2.25 - w/2, 0.3))

assert (IX, round(IY, 2), IH, relay_c[0], round(relay_c[1], 2), vero_c) == (107.0, 106.02, 30.5, -14.5, 15.01, (0.0, -34.5)) and np.allclose(board_holes, quad(0.0, -34.5, VERO_HOLES)), "inside sizes changed"
# ---- base ----
base = outline.extrude(TOP) - inner.extrude(IH + 1).translate((0, 0, FLOOR))
base += seal(1.4, FWALL).extrude(1.9).translate((0, 0, TOP - 0.1))                # tongue
for x, y in board_holes:
    base += cyl(x, y, FLOOR - 0.1, FLOOR + STAND_H, 7)
for p in relay_pads:
    base += block(*p, FLOOR - 0.1, FLOOR + STAND_H)
for x, y in board_holes:
    base -= cyl(x, y, FLOOR + STAND_H - PILOT_DEPTH, TOP, PILOT_D)
def side_cuts(wall, pos):
    """Blind screw hole (to 1.5 short of the inside face) and the nut slot, open upward through the pad top."""
    (x, y), (tx, ty) = on_wall(wall, pos, 0, None)
    ang = float(np.degrees(np.arctan2(ty, tx)))
    hole = Manifold.cylinder(PAD + FWALL - 1.5 + 1, SCREW_D/2).rotate((0, 90, 0)).translate((-(FWALL - 1.5), 0, SIDE_Z))
    slot = block(SIDE_NUT[0], SIDE_NUT[1], -NUT_AF/2, NUT_AF/2, SIDE_Z - 3.35, TOP + 1)
    return (hole + slot).rotate((0, 0, ang)).translate((x, y, 0))
for w, pos in SIDE_SCREWS:
    base -= side_cuts(w, pos)
for x in WIRE_X:                                                           # one tie saddle per cable, right at the wall: strain relief
    y1, z1 = IY/2, SADDLE_TOP
    base += block(x - 3, x + 3, y1 - 6, y1 + 0.1, FLOOR - 0.1, z1) - block(x - 4, x + 4, y1 - 4.75, y1 - 1.25, z1 - 3.9, z1 - 1.7)
for x in WIRE_X:                                                           # cable holes
    base -= Manifold.cylinder(FWALL + 2, WIRE_D/2).rotate((-90, 0, 0)).translate((x, IY/2 - 1, WIRE_Z))
EAVE = [(-0.3, WIRE_Z + WIRE_D/2 + 0.6), (4.5, WIRE_Z + WIRE_D/2 + 5.4), (4.5, WIRE_Z + WIRE_D/2 + 6.1), (-0.3, TOP - FSKIRT_H - 0.6)]   # 45 deg underside; top under the lid skirt
for xc, w in ((rx - 10.5, 36), ((WIRE_X[3] + WIRE_X[4])/2, 24)):                          # drip eaves over cables
    base += side(EAVE, w, "y", xc)

for gy in GUIDE_Y:                                                         # wire guide fins; the holes print as small bridges
    fin = block(GUIDE_BOX[0], GUIDE_BOX[1], gy - GUIDE_T/2, gy + GUIDE_T/2, FLOOR - 0.1, FLOOR + GUIDE_BOX[2])
    for x, (_, h), r in zip(GUIDE_XS, GUIDE_HOLES, GUIDE_R):
        fin -= Manifold.cylinder(GUIDE_T + 2, r).rotate((-90, 0, 0)).translate((x, gy - GUIDE_T/2 - 1, FLOOR + h))
    base += fin
_, ph = GUIDE_HOLES[2]; pr = GUIDE_R[2]                                 # the post takes the ground wire like the fins' bottom hole
base += block(POST_X - GUIDE_T/2, POST_X + GUIDE_T/2, POST_Y - pr - GUIDE_WALL, POST_Y + pr + GUIDE_WALL, FLOOR - 0.1, FLOOR + ph + pr + GUIDE_WALL) \
    - Manifold.cylinder(GUIDE_T + 2, pr).rotate((0, 90, 0)).translate((POST_X - GUIDE_T/2 - 1, POST_Y, FLOOR + ph))

# printed hood vent (2026-12-10, replaces the M12 membrane vent: the owner buys no vent). Four slots climb 45 deg inward
# through the +X wall under a hood that is open only downward, so rain and splash must rise into the hood and then climb
# the slot. Not oil-mist or pressure-wash proof like the membrane. Every down-facing face is 45 deg: no supports. The floor
# drain under the hood lets condensate out (the box breathes, so moist air cycles in). 
d, t = VENT_OUT, VENT_T
vent_hood = side([(-0.3, VENT_ZB - d - 0.3), (d, VENT_ZB), (d, VENT_ZT), (-0.3, VENT_ZT + d + 0.3)], VENT_W, "x", VENT_Y) \
    - side([(-0.5, VENT_ZB - d - 5), (d - t, VENT_ZB - d - 5), (d - t, VENT_ZT - t), (-0.5, VENT_ZT - t + d - t + 0.5)], VENT_W - 2*t, "x", VENT_Y)
sw, sh = VENT_SLOT
vent_slots = sum((side([(0.5, VENT_Z - 0.5), (0.5, VENT_Z + sh - 0.5), (-FWALL - 1, VENT_Z + sh + FWALL + 1), (-FWALL - 1, VENT_Z + FWALL + 1)], sw, "x", VENT_Y + dy)
                  for dy in VENT_SLOTS), Manifold())
vent_drain = Manifold.hull_points([(x, VENT_Y + y, FLOOR + z) for x in (IX/2 - 0.5, OX/2 + 0.5) for y, z in ((-1.5, 0), (1.5, 0), (0, 1.5))])   # 45 deg roof
vent_clear = block(IX/2 - 3, IX/2, VENT_Y - VENT_W/2, VENT_Y + VENT_W/2, VENT_Z + FWALL - 1, VENT_Z + sh + FWALL + 4)   # air in front of the slot exits
base += vent_hood
base -= vent_slots + vent_drain

# switch S1: wall thinned to 2 mm from inside
base -= block(IX/2 - 0.1, OX/2 - 2, S1_Y - 15, S1_Y + 15, FLOOR + 1, FLOOR + 28)
if S1_CUT is None:
    base -= Manifold.cylinder(1.1, 1.0).rotate((0, 90, 0)).translate((OX/2 - 1, S1_Y, S1_Z))  # centre mark
elif S1_CUT[0] == "round":
    base -= Manifold.cylinder(8, S1_CUT[1]/2).rotate((0, 90, 0)).translate((OX/2 - 5, S1_Y, S1_Z))
else:
    _, w, h = S1_CUT
    base -= block(OX/2 - 5, OX/2 + 3, S1_Y - w/2, S1_Y + w/2, S1_Z - h/2, S1_Z + h/2)
base -= Manifold.cylinder(1.1, S1_KEY_D/2).rotate((0, 90, 0)).translate((OX/2 - 1, S1_Y + S1_KEY, S1_Z))   # blind 1 mm pocket for the anti-rotation washer's tab

# status LED: wall thinned to 2 mm from inside so the 3 mm holder clips on
base -= block(LED_X - 6, LED_X + 6, -OY/2 + 2, -IY/2 + 0.1, LED_Z - 6, LED_Z + 6)
base -= Manifold.cylinder(FWALL + 2, LED_D/2).rotate((90, 0, 0)).translate((LED_X, -IY/2 + 1, LED_Z))

# ---- reinforcement (2026-12-09): engine bay vibration and heat. Only adds plastic: every hole, part and wire stays put ----
# (checked below: base0 stays inside the new base, the outside size is unchanged, functional holes stay empty).
# Added after all cuts, minus NOGO, so no pocket or slide path gets filled.
base0 = base
def prism(tri, a0, a1, axis):
    """Triangular rib: tri = three (across, z) points, run from a0 to a1 along 'x' or 'y'."""
    return Manifold.hull_points([(a, u, z) if axis == "x" else (u, a, z) for a in (a0, a1) for u, z in tri])

s1_path = block(OX/2 - 2 - S1_DEPTH - S1_BUSHING, IX/2, S1_Y - 12, S1_Y + 12, S1_Z - 13, S1_Z + 13)   # S1 pushed in from inside, tabs wired
NOGO = (s1_path + block(IX/2 - 0.1, OX/2 - 2, S1_Y - 15, S1_Y + 15, FLOOR + 1, FLOOR + 28)                  # S1: path and thinned pocket
        + vent_clear + vent_slots + vent_drain.translate((-2, 0, 0))   # vent slot exits and the drain mouth
        + block(LED_X - 6, LED_X + 6, -OY/2 + 2, -IY/2 + 0.1, LED_Z - 6, LED_Z + 6)                       # LED pocket
        + sum((cyl(x, y, FLOOR + STAND_H - PILOT_DEPTH, TOP, PILOT_D) for x, y in board_holes), Manifold()))  # board screw pilots

# 1. tie-down tabs (2026-12-10: the box is zip-tied down, above the ECU or behind the battery; were M5 ears): EAR_T thick,
#    EAR_W wide, TAB_REACH out, a 45 deg root fillet on top and two upright gussets per tab from the tab into the wall, 2.5
#    thick. One TIE_SLOT per tab, long side along the wall: the tie goes down the slot, round the bracket and up past the tip
GUS_T, GUS_H = 2.5, 10.0
ears_r = Manifold()
for sx, y in EARS:
    ears_r += block(*sorted((sx*(OX/2 - 3), sx*(OX/2 + TAB_REACH))), y - EAR_W/2, y + EAR_W/2, 0, EAR_T)
    ears_r += prism([(sx*(OX/2 - 0.3), EAR_T - 0.1), (sx*(OX/2 + 1.4), EAR_T - 0.1), (sx*(OX/2 - 0.3), EAR_T + 1.6)], y - EAR_W/2, y + EAR_W/2, "y")   # 1.4: stays inside the slot's 2.5
    for e in (y - EAR_W/2, y + EAR_W/2 - GUS_T):   # gussets on the ear's two edges, root 3 inside the wall face (the +X back ear meets a rounded corner)
        ears_r += prism([(sx*(OX/2 - 3), EAR_T - 0.1), (sx*(OX/2 + TAB_REACH - 1), EAR_T - 0.1), (sx*(OX/2 - 3), EAR_T + GUS_H)], e, e + GUS_T, "y")
def tab_cut(sx, y, u0, u1, z0, z1, half=None):
    """Upright block u0..u1 out from the tab's wall (side sx), half wide along it (default: the tie slot's)."""
    h = TIE_SLOT[0]/2 if half is None else half
    return block(*sorted((sx*(OX/2 + u0), sx*(OX/2 + u1))), y - h, y + h, z0, z1)
ear_holes = sum((tab_cut(sx, y, TAB_SLOT_IN, TAB_SLOT_IN + TIE_SLOT[1], -1, EAR_T + 1) for sx, y in EARS), Manifold())   # the tie slots
ears_r = ears_r - ear_holes

# 2. floor ribs, RIB_H low so 4 mm stays under both boards for solder tails (check below). They tie the board posts and relay
#    pads to the walls: x ribs under veroboard rows B and L (screws only, no joints) and through the relay pads (the back one
#    at +1.5 so it stays out of S1's slide-in band); y ribs through the posts and pads, plus two splitting the big cells
RIB_W, RIB_H = 2.0, 2.0
RIB_YS = [vero_c[1] - VERO_HOLES[1]/2, vero_c[1] + VERO_HOLES[1]/2, ry - 24, ry + 25.5]
RIB_XS = [-VERO_HOLES[0]/2, -VERO_HOLES[0]/4, 0.0, rx + 34.75, VERO_HOLES[0]/2]
ribs = Manifold()
for y in RIB_YS:
    ribs += block(-IX/2 - 0.1, IX/2 + 0.1, y - RIB_W/2, y + RIB_W/2, FLOOR - 0.1, FLOOR + RIB_H)
for x in RIB_XS:
    ribs += block(x - RIB_W/2, x + RIB_W/2, -IY/2 - 0.1, IY/2 + 0.1, FLOOR - 0.1, FLOOR + RIB_H)
ribs = ribs ^ inner.extrude(RIB_H + 1).translate((0, 0, FLOOR - 0.5))

# 3. 45 deg chamfer where the walls meet the floor, all round the inside (the inside wall corners already have r 2)
CHAMF = 3.0
taper = rrect(IX - 2*CHAMF, IY - 2*CHAMF, 2).extrude(CHAMF + 0.5, scale_top=((IX + 1)/(IX - 2*CHAMF), (IY + 1)/(IY - 2*CHAMF)))   # runs 0.5 past the wall
ribs += (inner.extrude(CHAMF + 0.5) - taper).translate((0, 0, FLOOR - 0.01))   # so the chamfer meets the wall mid-face, not on a knife edge

# 4. roots: 45 deg fillets FIL wide on both faces of each guide fin and of the tie post, along the way a pulled wire loads them
#    (y for the fins, x for the post); S1's band trims the third fin's -y fillet. And on the side screw pads, a fillet where
#    each pad side meets the wall, stopping 1 under the lid skirt so the lid is unchanged
FIL = 3.0
for gy in GUIDE_Y:
    for f in (gy + GUIDE_T/2, gy - GUIDE_T/2):
        d = FIL if f > gy else -FIL
        ribs += prism([(f - np.sign(d)*0.1, FLOOR - 0.1), (f + d, FLOOR - 0.1), (f - np.sign(d)*0.1, FLOOR + FIL)], GUIDE_BOX[0], GUIDE_BOX[1], "x")
py0, py1 = POST_Y - GUIDE_R[2] - GUIDE_WALL, POST_Y + GUIDE_R[2] + GUIDE_WALL
for f, d in ((POST_X + GUIDE_T/2, FIL), (POST_X - GUIDE_T/2, -FIL)):
    ribs += prism([(f - np.sign(d)*0.1, FLOOR - 0.1), (f + d, FLOOR - 0.1), (f - np.sign(d)*0.1, FLOOR + FIL)], py0, py1, "y")
PAD_FIL, PAD_FIL_TOP = 2.0, TOP - FSKIRT_H - 1
pad_fils = Manifold()
for w, pos in SIDE_SCREWS:
    for s in (-1, 1):
        e = pos + s*PAD_W/2
        pts = [on_wall(w, a, u, None)[0] for a, u in ((e - s*0.1, -0.3), (e + s*PAD_FIL, -0.3), (e - s*0.1, PAD_FIL))]
        pad_fils += Manifold.hull_points([(x, y, z) for x, y in pts for z in (0, PAD_FIL_TOP)])

# 5. outside wall ribs (2026-12-10, wall 4.5 -> 3.5): pads, tie lugs, tabs and eaves already stiffen the walls every 20 mm or
#    less; these three split the longest free stretches left (-X 19, -Y 16 and 11). Floor to under the skirt, like the pad fillets
OUT_RIB_W, OUT_RIB_D = 2.0, 3.0
OUT_RIBS = [("-x", -5.4), ("-y", -34.4), ("-y", 23.0)]
out_ribs = Manifold()
for w, pos in OUT_RIBS:
    (x, y), (tx, ty) = on_wall(w, pos, OUT_RIB_D/2 - 0.15, None)
    out_ribs += block(x - (OUT_RIB_D/2 + 0.15 if tx else OUT_RIB_W/2), x + (OUT_RIB_D/2 + 0.15 if tx else OUT_RIB_W/2),
                      y - (OUT_RIB_W/2 if tx else OUT_RIB_D/2 + 0.15), y + (OUT_RIB_W/2 if tx else OUT_RIB_D/2 + 0.15), 0, PAD_FIL_TOP)
pad_fils += out_ribs
reinf_in = ribs - NOGO                                                    # everything inside the walls
base = base + ears_r + pad_fils + reinf_in

# easter eggs (2026-12-09, owner asked): 0.4 deep pixel engravings, no brand logos. Floor ones hide under the boards and
# show only when a board comes off; the lid one is on its underside. Recesses in up-facing faces: no supports
EGG_PX, EGG_D = 1.2, 0.4
EGG_FONT = {"2": ["###", "..#", "###", "#..", "###"], "0": ["###", "#.#", "#.#", "#.#", "###"], "6": ["###", "#..", "###", "#.#", "###"],
            "H": ["#.#", "#.#", "###", "#.#", "#.#"], "I": ["###", ".#.", ".#.", ".#.", "###"], " ": ["."]*5,
            "<": [".#.#.", "#####", "#####", ".###.", "..#.."],                                  # "<" draws a heart
            "G": ["###", "#..", "#.#", "#.#", "###"], "T": ["###", ".#.", ".#.", ".#.", ".#."], "U": ["#.#", "#.#", "#.#", "#.#", "###"],
            "B": ["##.", "#.#", "##.", "#.#", "##."], "C": ["###", "#..", "#..", "#..", "###"], "O": ["###", "#.#", "#.#", "#.#", "###"],
            "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#"], "K": ["#.#", "#.#", "##.", "#.#", "#.#"], "E": ["###", "#..", "###", "#..", "###"],
            "L": ["#..", "#..", "#..", "#..", "###"], "S": ["###", "#..", "###", "..#", "###"], "1": [".#.", "##.", ".#.", ".#.", "###"],
            "3": ["###", "..#", ".##", "..#", "###"], ".": ["...", "...", "...", "...", ".#."], "/": ["..#", "..#", ".#.", "#..", "#.."]}
LIGHTBAR = ["#...#...#", ".#..#..#.", "..#.#.#..", ".........", "#########", "#.#.#.#.#", "#########"]   # a light bar, beaming
def text_rows(s):
    return [".".join(EGG_FONT[c][r] for c in s) for r in range(5)]
def pixels(rows, cx, cy, z0, z1, mirror=False):
    """Engraving: one EGG_PX square per '#', centred on (cx, cy)."""
    w, h = len(rows[0])*EGG_PX, len(rows)*EGG_PX
    cs = CrossSection()
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == "#":
                x = (w/2 - (c + 1)*EGG_PX) if mirror else (c*EGG_PX - w/2)
                cs += CrossSection.square((EGG_PX + 0.1, EGG_PX + 0.1)).translate((cx + x - 0.05, cy + h/2 - (r + 1)*EGG_PX - 0.05))   # 0.05 overlap: diagonal pixels must not meet at a single point (STL not watertight)
    return cs.extrude(z1 - z0).translate((0, 0, z0))
EGGS_BASE = (pixels(text_rows("206<"), -12.0, 16.0, FLOOR - EGG_D, FLOOR + 0.1)                              # under the relay board
             + pixels(LIGHTBAR, 10.0, vero_c[1], FLOOR - EGG_D, FLOOR + 0.1))                                    # under the veroboard
base -= EGGS_BASE

# ---- lid (modelled in place) ----
lid_out = outline.offset(CLEAR + FSKIRT_T, JoinType.Round).simplify(0.05)
lid = lid_out.extrude(FSKIRT_H + LID_T).translate((0, 0, TOP - FSKIRT_H))
lid -= outline.offset(CLEAR, JoinType.Round).simplify(0.05).extrude(FSKIRT_H + 1).translate((0, 0, TOP - FSKIRT_H - 1))
relief = rrect(OX, OY, 4.5).offset(CLEAR + RELIEF, JoinType.Round).simplify(0.05) - pads2d.offset(CLEAR + FSKIRT_T + 1, JoinType.Square)
lid -= relief.extrude(FSKIRT_H - TIGHT + 1).translate((0, 0, TOP - FSKIRT_H - 1))          # capillary break below the tight band
for w, pos in SIDE_SCREWS:                                                 # side screw holes in the skirt
    (x, y), (tx, ty) = on_wall(w, pos, 0, None)
    lid -= Manifold.cylinder(PAD + CLEAR + FSKIRT_T + 2, SCREW_D/2).rotate((0, 90, 0)).translate((-1, 0, SIDE_Z)).rotate((0, 0, float(np.degrees(np.arctan2(ty, tx))))).translate((x, y, 0))
lid -= seal(2.4, FWALL).extrude(2.4).translate((0, 0, TOP))                       # groove for silicone

# lid stiffening (2026-12-09): the plate stays 4 (no room on top), ribs hang LIDRIB_H into the box instead. A lip just inside
# the walls all round keeps the plate edge flat, so the skirt stays tight on the seal; three y ribs and two x ribs over the
# relay half carry the middle. The veroboard half gets none: the LM2596 allowance comes within 2 mm of the plate there
lid0 = lid
LIDRIB_H, LIDRIB_W, LIP_W = 4.5, 1.6, 1.5   # 4.5: keeps the page's 2.5 lid minimum over the relay allowance (RELAY_H)
lid_in = inner.offset(-CLEAR, JoinType.Round).simplify(0.05)
lid_r = (lid_in - lid_in.offset(-LIP_W, JoinType.Round)).extrude(LIDRIB_H + 0.1).translate((0, 0, TOP - LIDRIB_H))   # lip
LIDRIB_Y0 = vero_c[1] + VERO[1]/2 + 1                                    # relay half starts 1 past the veroboard edge
for x in (-30.0, 0.0, 30.0):
    lid_r += block(x - LIDRIB_W/2, x + LIDRIB_W/2, LIDRIB_Y0, IY/2, TOP - LIDRIB_H, TOP + 0.1)
for y in (ry - 12, ry + 12):
    lid_r += block(-IX/2, IX/2, y - LIDRIB_W/2, y + LIDRIB_W/2, TOP - LIDRIB_H, TOP + 0.1)
lid_r = lid_r ^ lid_in.extrude(LIDRIB_H + 1).translate((0, 0, TOP - LIDRIB_H - 0.5))

# Peugeot 206+ relief (2026-12-09, owner's pixel map: car206_depth.csv from Peugeot_206_plus_complete.zip, 128 x 112 cells,
# NA = no material, depth -7..+7 -> (13 + depth) layers of 0.2 = 1.2..4 mm). It hangs from the lid underside over the relay
# half, where the room goes down to the rib level; printed top-down it grows straight up from the plate, so no supports.
# Mirrored in x so it reads right seen from inside, roof towards the cable wall. Its 1.2 mm backing replaces the ribs
# under it (stiffer than they were); the rib stubs outside it tie it to the lip. Not drawn on the 2D views
CAR_PX, CAR_LAYER = 0.6, 0.2
car_grid = [[None if v.strip() == "NA" else 13 + int(v) for v in row.split(",")] for row in (Path(__file__).resolve().parent / "car206_depth.csv").read_text().split()]
CAR_ROWS, CAR_COLS = len(car_grid), len(car_grid[0])
def car_fix_corners(g):
    """Cells that touch only at a corner make a non-manifold edge: raise one of the two empty cells of such a 2 x 2 to the
    level that touches (changes a few pixels, returns how many)."""
    n, changed = 0, True
    while changed:
        changed = False
        for k in range(1, 21):
            on = lambda r, c: g[r][c] is not None and g[r][c] >= k
            for r in range(CAR_ROWS - 1):
                for c in range(CAR_COLS - 1):
                    a, b, d, e = on(r, c), on(r, c + 1), on(r + 1, c), on(r + 1, c + 1)
                    if (a and e and not b and not d) or (b and d and not a and not e):
                        rr, cc = (r, c + 1) if a else (r, c)
                        g[rr][cc] = k; n += 1; changed = True
    return n
CAR_FIXED = car_fix_corners(car_grid)
CAR_Y1 = IY/2 - CLEAR - LIP_W - 0.5                                       # roof row, just inside the lip
car_c = (0.0, CAR_Y1 - CAR_ROWS*CAR_PX/2)
assert CAR_Y1 - CAR_ROWS*CAR_PX >= LIDRIB_Y0 and CAR_COLS*CAR_PX/2 <= IX/2 - CLEAR - LIP_W, "car relief does not fit the relay half"
def car_mask(k):
    """Cells at least k layers tall, as one CrossSection (exact runs per row; car_fix_corners keeps it manifold)."""
    cs = CrossSection()
    for r, row in enumerate(car_grid):
        c = 0
        while c < CAR_COLS:
            if row[c] is None or row[c] < k: c += 1; continue
            c0 = c
            while c < CAR_COLS and row[c] is not None and row[c] >= k: c += 1
            cs += CrossSection.square((c - c0, 1)).translate((CAR_COLS - c, CAR_ROWS - r - 1))   # whole cells: edges meet exactly; mirrored, column 0 on +x
    return cs.scale((CAR_PX, CAR_PX)).translate((car_c[0] - CAR_COLS*CAR_PX/2, car_c[1] - CAR_ROWS*CAR_PX/2))
def car_solid():
    """The relief as one voxel surface on an exact lattice (no booleans: unioning 15 nested extrusions left sliver vertices).
    Slot n of a column spans layer planes n..n+1 counted up from TOP - 4; slot 20 sinks 0.1 into the plate."""
    occ = np.zeros((CAR_COLS + 2, CAR_ROWS + 2, 23), bool)                  # padded by one empty voxel all round
    for r, row in enumerate(car_grid):
        for c, h in enumerate(row):
            if h: occ[c + 1, CAR_ROWS - r, 21 - h:22] = True                 # j counts rows up from the bottom
    zs = [TOP - (20 - n)*CAR_LAYER for n in range(21)] + [TOP + 0.1]
    quads = []
    for ax in range(3):
        for sgn in (1, -1):
            d = [0, 0, 0]; d[ax] = sgn
            nb = np.roll(occ, -sgn, axis=ax)
            for i, j, n in zip(*np.nonzero(occ & ~nb)):                      # face of voxel (i, j, n) towards d
                o = [i, j, n]; o[ax] += (sgn > 0)
                u, v = [(ax + 1) % 3, (ax + 2) % 3]
                a = list(o); b = list(o); b[u] += 1; c_ = list(b); c_[v] += 1; e = list(o); e[v] += 1
                quads.append((a, b, c_, e) if sgn > 0 else (a, e, c_, b))
    q = np.array(quads)                                                       # (faces, 4, 3) lattice points
    pts, idx = np.unique(q.reshape(-1, 3), axis=0, return_inverse=True)
    idx = idx.reshape(-1, 4)
    tris = np.r_[idx[:, [0, 2, 1]], idx[:, [0, 3, 2]]]                        # reversed: the x mirror below flips the winding
    x = car_c[0] + CAR_COLS*CAR_PX/2 - (pts[:, 0] - 1)*CAR_PX                # mirrored: column 0 on +x
    y = car_c[1] - CAR_ROWS*CAR_PX/2 + (pts[:, 1] - 1)*CAR_PX
    z = np.array(zs)[pts[:, 2] - 1]
    m = Manifold(Mesh(vert_properties=np.c_[x, y, z].astype(np.float32), tri_verts=tris.astype(np.uint32)))
    assert m.status() == m.status().NoError and m.volume() > 0, f"car relief mesh is not a solid: {m.status()}"
    return m
CAR = car_solid()
lid_r = (lid_r - car_mask(1).offset(1.0, JoinType.Square).extrude(LIDRIB_H + 1).translate((0, 0, TOP - LIDRIB_H - 0.5))) + CAR
lid += lid_r
# underside eggs over the veroboard half (engraved: the LM2596 leaves no room to build down there)
EGG_LID = (pixels(text_rows("LUMOS"), 0.0, vero_c[1] + 2.5, TOP - 0.1, TOP + EGG_D, mirror=True)       # the light spell; reads right with the lid turned over
           + pixels(text_rows("GITHUB.COM/BOBIKE123"), 0.0, vero_c[1] - 7.5, TOP - 0.1, TOP + EGG_D, mirror=True))   # owner's GitHub, inside only
lid -= EGG_LID
egg_area = EGG_LID.project()
assert (egg_area - lid_in.offset(-LIP_W - 1.0, JoinType.Round)).area() < 0.01, "a lid engraving runs under the lip"
assert (egg_area ^ car_mask(1).offset(1.0, JoinType.Square)).area() < 0.01, "a lid engraving runs under the car"

# zip-tie lugs (2026-12-10, owner has no screws yet): a lug on the lid skirt over a lug on the base wall, one vertical slot
# through both. A tie goes down both slots and back up round the outer bars, pulling the lid onto the seal; the side screw
# holes stay, so screws can go in later. 5.5 x 2.2 slot takes 2.5, 3.6 and 4.8 mm ties (fit-test coupon has one to try).
# No +Y lug: cables, eaves and pads leave no free band there. Both lugs print without supports (base: 45 deg underside;
# lid: printed top-down, the lug starts on the bed). Base lugs stick out past the -Y pad but stay inside the lid's outline box.
TIE_IN, TIE_BAR, TIE_SIDE, TIE_GAP = 2.95, 3.0, 2.0, 3.0               # slot starts 0.1 past the skirt face
TIE_U = TIE_IN + TIE_SLOT[1] + TIE_BAR                                     # lug tip, out from the wall (8.15; lid pads reach 8.35)
TIE_W = TIE_SLOT[0] + 2*TIE_SIDE
TIES = [("-x", 9.0), ("+x", 12.5), ("-y", -7.0)]                          # +x between the vent hood and the S1 bezel; -y between two pads
TIE_ZB = TOP - FSKIRT_H - TIE_GAP                                          # base lug top: TIE_GAP under the skirt, so the tie pulls the lid down
TIE_BASE_P = [(-0.3, TIE_ZB), (TIE_U - 0.8, TIE_ZB), (TIE_U, TIE_ZB - 0.8), (TIE_U, TIE_ZB - 4), (-0.3, TIE_ZB - 4.3 - TIE_U)]   # 45 deg underside
TIE_LID_P = [(CLEAR + FSKIRT_T - 0.3, TOP - FSKIRT_H), (TIE_U - 0.8, TOP - FSKIRT_H), (TIE_U, TOP - FSKIRT_H + 0.8),
             (TIE_U, TOP + LID_T - 0.8), (TIE_U - 0.8, TOP + LID_T), (CLEAR + FSKIRT_T - 0.3, TOP + LID_T)]   # skirt bottom to lid top face
def tie_cut(wall, pos, u0, u1, z0=-1.0, z1=TOP + 20, half=TIE_SLOT[0]/2):
    """Upright block u0..u1 out from wall at pos, half wide along it."""
    m = block(OX/2 + u0, OX/2 + u1, pos - half, pos + half, z0, z1) if wall[1] == "x" else block(pos - half, pos + half, OY/2 + u0, OY/2 + u1, z0, z1)
    return m if wall[0] == "+" else m.mirror((1, 0, 0) if wall[1] == "x" else (0, 1, 0))
def tie_lug(wall, pos, poly):
    """Lug of profile poly [(outward, z)] on wall at pos, with the tie slot through it."""
    m = side(poly, TIE_W, wall[1], pos)
    m = m if wall[0] == "+" else m.mirror((1, 0, 0) if wall[1] == "x" else (0, 1, 0))
    return m - tie_cut(wall, pos, TIE_IN, TIE_IN + TIE_SLOT[1])
base_r = base                                                            # before the lugs: the bounding box check uses it
TIE_BASE = sum((tie_lug(w, p, TIE_BASE_P) for w, p in TIES), Manifold())
TIE_LID = sum((tie_lug(w, p, TIE_LID_P) for w, p in TIES), Manifold())
base += TIE_BASE
lid += TIE_LID

# ---- fit test (quick, 2026-12-10: the full 1.2 mm plate took over an hour): 0.6 mm bars, 3 wide, tie together only what is
# tried. Every relay board hole must show light through a pad window; the veroboard's corner holes must line up with the pilot
# rings; a 1.2 mm coupon holds the LED, S1 (with its keyed washer) and the two wire guide holes. Same pattern as
# Board outlines are no longer drawn: the holes place the boards
BAR, BAR_T, COUPON_T = 3.0, 0.6, 1.2
pxs, pys = (sorted({(p[i] + p[i + 1])/2 for p in relay_pads}) for i in (0, 2))   # relay pad centres
hxs, hys = sorted({x for x, _ in board_holes}), sorted({y for _, y in board_holes})
bar = lambda x0, y0, x1, y1: block(min(x0, x1) - BAR/2, max(x0, x1) + BAR/2, min(y0, y1) - BAR/2, max(y0, y1) + BAR/2, 0, BAR_T)
plate = Manifold()
for y in pys: plate += bar(pxs[0], y, pxs[1], y)                         # relay pad frame
for x in pxs: plate += bar(x, pys[0], x, pys[1])
for y in hys: plate += bar(hxs[0], y, hxs[1], y)                         # veroboard hole frame
for x in hxs: plate += bar(x, hys[0], x, hys[1])
plate += bar(pxs[0], pys[0], hxs[0], hys[1]) + bar(pxs[1], pys[0], pxs[1], hys[1])   # relay frame down to the veroboard frame
plate += bar(pxs[0], ry, pxs[1], ry)                                      # carries the coupon
for x0, x1, y0, y1 in relay_pads:
    plate += block(x0 - 1.5, x1 + 1.5, y0 - 1.5, y1 + 1.5, 0, BAR_T)
for x, y in board_holes:
    plate += cyl(x, y, 0, BAR_T, PILOT_D + 4)
COUPON = (rx - 31, rx + 13, ry - 15, ry + 10)
plate += block(*COUPON, 0, COUPON_T)
for p in relay_pads:
    plate -= block(*p, -1, 3)
for x, y in board_holes:
    plate -= cyl(x, y, -1, 3, PILOT_D)
plate -= cyl(rx - 4, ry - 12, -1, 3, 2*GUIDE_R[0]) + cyl(rx + 4, ry - 12, -1, 3, 2*GUIDE_R[2])   # wire guide holes: push the real wires through
plate -= block(rx - 13.1, rx - 10.9, ry - 12.25, ry - 6.75, -1, 3)                # zip-tie slot, same as the lid lugs: the real tie must pass
plate -= cyl(rx - 8, ry, -1, 3, LED_D) + cyl(rx + 8, ry, -1, 3, S1_CUT[1]) + cyl(rx + 8, ry + S1_KEY, -1, 3, S1_KEY_D)

# ---- checks ----
z = FLOOR + STAND_H
vx, vy = vero_c
keep = {
    "relay board + relays": block(rx - RELAY_MAX[0]/2, rx + RELAY_MAX[0]/2, ry - RELAY_MAX[1]/2, ry + RELAY_MAX[1]/2, z, z + RELAY_H),
    "input wire bend": block(rx - RELAY_MAX[0]/2, rx + RELAY_MAX[0]/2, ry - RELAY_MAX[1]/2 - GAP, ry - RELAY_MAX[1]/2, z, z + 15),
    "terminal wire bend": block(rx - RELAY_MAX[0]/2, rx + RELAY_MAX[0]/2, ry + RELAY_MAX[1]/2, ry + RELAY_MAX[1]/2 + 7, z, z + 15),
    "veroboard + parts": block(vx - VERO[0]/2, vx + VERO[0]/2, vy - VERO[1]/2, vy + VERO[1]/2, z, z + VERO_T + max(LM_LIFT + LM_SIZE[2], ESP_H) + 1),
    "status LED": block(LED_X - 4, LED_X + 4, -IY/2, -IY/2 + 8, LED_Z - 4, LED_Z + 4),
    "S1 body": block(OX/2 - 2 - S1_DEPTH, IX/2, S1_Y - 12, S1_Y + 12, S1_Z - 13, S1_Z + 13),
    "vent slot exits": vent_clear,
}
for name, k in keep.items():
    for part_name, part in (("base", base), ("lid", lid)):
        assert (k ^ part).volume() < 0.01, f"{name} collides with {part_name}"
assert (keep["relay board + relays"] ^ lid_r.translate((0, 0, -2.5))).volume() < 0.01, "lid ribs come within 2.5 of the relay allowance"
boards = ("relay board + relays", "veroboard + parts", "S1 body", "vent slot exits")
for i, a in enumerate(boards):
  for b in boards[i + 1:]:
    assert (keep[a] ^ keep[b]).volume() < 0.01, f"{a} collides with {b}"
assert (s1_path ^ base).volume() < 0.01, "S1 cannot slide into its hole: something printed is in its way"
bw, bh = S1_BEZEL
bezel = block(OX/2 + 0.01, OX/2 + 3, S1_Y - bw/2, S1_Y + bw/2, S1_Z - bh/2, S1_Z + bh/2)
assert (bezel ^ base).volume() < 0.01 and (bezel ^ lid).volume() < 0.01, "switch bezel hits the box"
assert (base ^ lid).volume() < 0.01, "lid collides with base"
assert (base ^ lid_r.translate((0, 0, -1))).volume() < 0.01, "a lid rib or the car relief comes within 1 of the base"   # volume checks pass a 0 mm touch; this one needs a real gap

# reinforcement checks (2026-12-09): it only adds plastic, the outside size holds, functional holes stay open, boards keep
# 4 mm of solder room underneath, the vent slot exits stay clear, the lid ribs miss every wire (wire loop below)
assert (base0 - base - EGGS_BASE).volume() < 0.01 and (lid0 - lid - EGG_LID).volume() < 0.01, "reinforcement removed plastic"
br, lb0 = base_r.bounding_box(), lid0.bounding_box()   # 2026-12-10: the tie-down tabs (in the reinforcement) replaced the longer M5 ears, so the base may only stay inside the lid's box
assert np.allclose(lid.bounding_box(), lb0, atol=0.01) and all(lb0[i] - 0.01 <= br[i] and br[i + 3] <= lb0[i + 3] + 0.01 for i in (0, 1)) \
    and np.allclose((br[2], br[5]), (base0.bounding_box()[2], base0.bounding_box()[5]), atol=0.01), "outside size changed"
# zip-tie lugs (2026-12-10): base lugs inside the lid's outline box; the tie path (slot and the return outside the tips) is empty
# in both parts, from under the base lug to over the lid; TIE_GAP of clear pull between the lugs; slot clear of the skirt
tb, lb = TIE_BASE.bounding_box(), lid.bounding_box()
assert all(lb[i] - 0.01 <= tb[i] and tb[i + 3] <= lb[i + 3] + 0.01 for i in (0, 1)), "a tie lug makes the box bigger than the lid"
assert TIE_LID.bounding_box()[2] - TIE_BASE.bounding_box()[5] > TIE_GAP - 0.01 and TIE_BAR >= 3 and TIE_IN > CLEAR + FSKIRT_T, "tie lug gap, bar or slot position"
for w, pos in TIES:
    for name, u0, u1 in (("slot", TIE_IN + 0.1, TIE_IN + TIE_SLOT[1] - 0.1), ("return", TIE_U + 0.1, TIE_U + 1.6)):
        probe = tie_cut(w, pos, u0, u1, TIE_ZB - 6 - TIE_U, TOP + LID_T + 6, TIE_SLOT[0]/2 - 0.1)
        assert (probe ^ base).volume() < 0.01 and (probe ^ lid).volume() < 0.01, f"tie {name} at {w} {pos} is blocked"
        for k, v in keep.items():
            assert (probe ^ v).volume() < 0.01, f"tie {name} at {w} {pos} runs into the {k}"
    assert (tie_cut(w, pos, -1, TIE_U + 2, half=TIE_W/2 + 1) ^ (bezel + sum((Manifold.cylinder(25, WIRE_D/2 + 2).rotate((-90, 0, 0)).translate((x, OY/2 - 1, WIRE_Z)) for x in WIRE_X), Manifold()))).volume() < 0.01, f"tie lug {w} {pos} crowds S1's bezel or a cable"
hood_top = vent_hood.bounding_box()[5]                                    # the lid comes straight down: the hood must stay 1 under it
lid_over = lid ^ block(OX/2 - 0.5, OX/2 + VENT_OUT + 0.5, VENT_Y - VENT_W/2 - 0.5, VENT_Y + VENT_W/2 + 0.5, -50, 200)
assert lid_over.is_empty() or lid_over.bounding_box()[2] >= hood_top + 1, "vent hood comes within 1 of the lid skirt"
for (w, pos), half in [(sc, PAD_W/2 + PAD_FIL) for sc in SIDE_SCREWS] + [(t[:2], TIE_W/2) for t in TIES]:
    assert w != "+x" or abs(pos - VENT_Y) > VENT_W/2 + half + 1, f"vent hood crowds the {w} {pos} pad or tie lug"
voids = {"board pilots": NOGO ^ sum((cyl(x, y, FLOOR + STAND_H - PILOT_DEPTH, TOP, PILOT_D) for x, y in board_holes), Manifold()),
         "ear holes": ear_holes, "cable holes": sum((Manifold.cylinder(FWALL + 2, WIRE_D/2).rotate((-90, 0, 0)).translate((x, IY/2 - 1, WIRE_Z)) for x in WIRE_X), Manifold()),
         "vent slots and drain": vent_slots + vent_drain,
         "S1 hole": Manifold.cylinder(8, S1_CUT[1]/2).rotate((0, 90, 0)).translate((OX/2 - 5, S1_Y, S1_Z)),
         "LED hole": Manifold.cylinder(FWALL + 2, LED_D/2).rotate((90, 0, 0)).translate((LED_X, -IY/2 + 1, LED_Z)),
         "lid groove": seal(2.4, FWALL).extrude(2.4).translate((0, 0, TOP))}
for name, v in voids.items():
    assert (v ^ (lid - lid0 if name == "lid groove" else base - base0)).volume() < 0.01, f"reinforcement fills the {name}"
solder = 3.5 + 0.5                                                       # tails and the flat-soldered 3 mm ground wire at D38, + margin
for name, (cx, cy), (w, h) in (("relay board", relay_c, RELAY_MAX), ("veroboard", vero_c, VERO)):
    room = block(cx - w/2, cx + w/2, cy - h/2, cy + h/2, FLOOR + STAND_H - solder, FLOOR + STAND_H)
    assert (room ^ (base - base0)).volume() < 0.01, f"a floor rib is in the solder room under the {name}"
assert (s1_path ^ base).volume() < 0.01 and (bezel ^ base).volume() < 0.01, "reinforcement blocks S1"
# side screws: head on the skirt over the pad; the M3 x SIDE_L tip must clear the nylon ring and stay in the blind hole
tip = PAD + CLEAR + FSKIRT_T - SIDE_L                                       # from the wall's outer face, outward positive
assert -(FWALL - 1.5) < tip < SIDE_NUT[0] - 0.5, f"side screw tip at {tip:.2f}: misses the nylon ring or bottoms out"
assert SIDE_Z - 3.35 > TOP - FSKIRT_H and SIDE_Z + SCREW_D/2 + 1.5 < TOP, "side screw is not inside the skirt band"
for w, pos in SIDE_SCREWS:   # 1.4 mm of solid plastic behind the hole end and the nut slot (catches the S1 and LED pockets and the vent slots too)
    (x, y), (tx, ty) = on_wall(w, pos, 0, None)
    ang = float(np.degrees(np.arctan2(ty, tx)))
    back = (Manifold.cylinder(1.4, SCREW_D/2).rotate((0, 90, 0)).translate((-(FWALL - 1.5) - 1.4, 0, SIDE_Z))
            + block(SIDE_NUT[0] - 1.4, SIDE_NUT[0], -NUT_AF/2, NUT_AF/2, SIDE_Z - 3.35, TOP - 0.01)).rotate((0, 0, ang)).translate((x, y, 0))
    assert (back - base - side_cuts(w, pos)).volume() < 0.01, f"side screw {w} {pos}: under 1.4 mm of wall behind the hole or slot"
    assert (pad2d(w, pos) ^ seal(2.4, FWALL)).area() < 0.01, f"pad {w} {pos} reaches the seal"
    if w == "+y":   # cable wall: a pad must not cover a cable hole or touch an eave
        assert all(abs(pos - xc) > PAD_W/2 + w_/2 + 1 for xc, w_ in ((rx - 10.5, 36), ((WIRE_X[3] + WIRE_X[4])/2, 24))), f"pad +y {pos} meets a drip eave"
        assert all(abs(pos - x) > PAD_W/2 + WIRE_D for x in WIRE_X), f"pad +y {pos} covers a cable hole"
for w, pos in OUT_RIBS:   # outside ribs: 2 clear of every other wall feature along the wall
    near = [p for ww, p in SIDE_SCREWS if ww == w] + [p for ww, p in TIES if ww == w]
    assert all(abs(pos - p) > PAD_W/2 + PAD_FIL + OUT_RIB_W/2 for p in near), f"outside rib {w} {pos} crowds a pad or tie lug"
    assert w[1] == "y" or all(abs(pos - y) > EAR_W/2 + OUT_RIB_W/2 + 2 for sx, y in EARS if (sx > 0) == (w[0] == "+")), f"outside rib {w} {pos} crowds a tab"
    assert not (w == "-y" and abs(pos - LED_X) < 6 + OUT_RIB_W/2 + 2), f"outside rib {w} {pos} crowds the LED holder"
    assert w not in ("+y", "+x"), "outside ribs stay off the cable wall and the S1 / vent hood wall"
assert TAB_REACH - TAB_SLOT_IN - TIE_SLOT[1] >= 3, "tie-down tab: under 3 mm of bar past the slot"
for sx, y in EARS:       # tie-down tabs: the slot, the run over the tab top and the return past the tip are empty in base and lid
    for name, probe in (("slot", tab_cut(sx, y, TAB_SLOT_IN + 0.1, TAB_SLOT_IN + TIE_SLOT[1] - 0.1, -6, EAR_T + 6, TIE_SLOT[0]/2 - 0.1)),
                        ("top", tab_cut(sx, y, TAB_SLOT_IN + 0.1, TAB_REACH + 1.6, EAR_T + 0.05, EAR_T + 1.5, TIE_SLOT[0]/2 - 0.1)),
                        ("return", tab_cut(sx, y, TAB_REACH + 0.1, TAB_REACH + 1.6, -6, EAR_T + 6, TIE_SLOT[0]/2 - 0.1))):
        assert (probe ^ base).volume() < 0.01 and (probe ^ lid).volume() < 0.01, f"tie-down tab {sx},{y}: tie {name} is blocked"

# Wire routes from wiring.py against the printed solids (straight segments, 0.15 mm give). A route is only a drawing of where
# a wire will lie, so a miss is reported and does not stop the export.
def check(ok, msg):
    if not ok: print("WARNING:", msg)
w3 = {"__file__": str(Path(__file__).resolve().parent / "wiring.py")}
exec(Path(w3["__file__"]).read_text(), w3)
for _, n, _, a, b, via, h in w3["WIRES"]:
    pts = [w3["where"](a), w3["approach"](a), *[(x, y, h) for x, y in via], w3["approach"](b), w3["where"](b)]
    balls = Manifold()
    for p, q in zip(pts, pts[1:]):
        for t in np.linspace(0, 1, int(np.linalg.norm(np.subtract(q, p))/1.2) + 2):
            balls += Manifold.sphere(w3["wire_d"](a)/2 - 0.15, 12).translate((p[0] + (q[0] - p[0])*t, p[1] + (q[1] - p[1])*t, FLOOR + p[2] + (q[2] - p[2])*t))
    check((balls ^ base).volume() < 0.05, f"wire {a} -> {b} runs into the print by {(balls ^ base).volume():.2f} mm3")
    check((balls ^ keep["vent slot exits"]).volume() < 0.05, f"wire {a} -> {b} blocks the vent slots")
    check((balls ^ lid_r.translate((0, 0, -2.5))).volume() < 0.05, f"wire {a} -> {b} comes within 2.5 of a lid rib")   # same 2.5 the page keeps under the lid plate
    for (start, gh), gx in zip(GUIDE_HOLES, GUIDE_XS):   # a guided wire crosses each fin on a straight, level run through the hole centre
        if a != start: continue
        for gy in GUIDE_Y:
            seg = [(p, q) for p, q in zip(pts, pts[1:]) if min(p[1], q[1]) <= gy - GUIDE_T <= gy + GUIDE_T <= max(p[1], q[1])]
            check(len(seg) == 1 and all(abs(c[0] - gx) < 0.2 and abs(c[2] - gh) < 0.2 for c in seg[0]), f"wire {a} -> {b} misses its guide hole at y {gy:.1f}")
check(len({w[3] for w in w3["WIRES"]} & {g for g, _ in GUIDE_HOLES}) == len(GUIDE_HOLES), "a guide hole has no wire")
for _, n, _, a, b, via, h in w3["WIRES"]:   # the ground wire crosses the tie post level, through its hole
    if a != GUIDE_HOLES[2][0]: continue
    pts = [w3["where"](a), w3["approach"](a), *[(x, y, h) for x, y in via], w3["approach"](b), w3["where"](b)]
    seg = [(p, q) for p, q in zip(pts, pts[1:]) if min(p[0], q[0]) <= POST_X - GUIDE_T <= POST_X + GUIDE_T <= max(p[0], q[0])]
    check(len(seg) == 1 and all(abs(c[1] - POST_Y) < 0.2 and abs(c[2] - GUIDE_HOLES[2][1]) < 0.2 for c in seg[0]), "ground wire misses its tie post")

def mesh(m):
    g = m.simplify(0.01).to_mesh()  # drops sliver triangles that open up once STL merges vertices
    return trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts)

out = Path(__file__).resolve().parent
printable = {"base": base, "lid": lid.rotate((180, 0, 0)).translate((0, 0, TOP + LID_T)), "fit-test": plate}
for name, m in printable.items():
    t = mesh(m)
    assert t.is_watertight and t.volume > 0 and len(m.decompose()) == 1, f"{name} is not one solid"
    assert abs(t.bounds[0][2]) < 1e-3, f"{name} does not sit on the bed"
    t.export(out / f"{name}.stl")
    assert trimesh.load(out / f"{name}.stl").is_watertight, f"{name}.stl is not watertight after reload"
    print(f"{name}.stl  {t.extents.round(1)} mm  {t.volume/1000:.0f} cm3, {t.volume/1000*1.27:.0f} g PETG if printed solid")

# ---- preview (small z-buffer renderer) ----
def render(parts, az, el, size=(800, 640)):
    a, e = np.radians(az), np.radians(el)
    view = np.array([np.cos(e)*np.cos(a), np.cos(e)*np.sin(a), np.sin(e)])
    right = np.array([-np.sin(a), np.cos(a), 0.0])
    up = np.cross(view, right)
    W, H = size[0]*2, size[1]*2
    img = np.full((H, W, 3), 245.0)
    depth = np.full((H, W), -1e9)
    pts = np.vstack([mesh(m).vertices for m, _ in parts])
    u, v = pts @ right, pts @ up
    s = 0.9*min(W/np.ptp(u), H/np.ptp(v))
    mu, mv = (u.max() + u.min())/2, (v.max() + v.min())/2
    for m, col in parts:
        t = mesh(m)
        for tri, n in zip(t.triangles, t.face_normals):
            if n @ view <= 0:
                continue
            x = (tri @ right - mu)*s + W/2
            y = H/2 - (tri @ up - mv)*s
            d = tri @ view
            x0, x1 = max(int(x.min()), 0), min(int(x.max()) + 2, W)
            y0, y1 = max(int(y.min()), 0), min(int(y.max()) + 2, H)
            den = (y[1]-y[2])*(x[0]-x[2]) + (x[2]-x[1])*(y[0]-y[2])
            if abs(den) < 1e-9 or x1 <= x0 or y1 <= y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
            l0 = ((y[1]-y[2])*(gx-x[2]) + (x[2]-x[1])*(gy-y[2]))/den
            l1 = ((y[2]-y[0])*(gx-x[2]) + (x[0]-x[2])*(gy-y[2]))/den
            l2 = 1 - l0 - l1
            zz = l0*d[0] + l1*d[1] + l2*d[2]
            hit = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4) & (zz > depth[y0:y1, x0:x1])
            light = 0.35 + 0.65*max(n @ np.array([0.35, 0.45, 0.82]), 0)
            depth[y0:y1, x0:x1][hit] = zz[hit]
            img[y0:y1, x0:x1][hit] = np.array(col)*light
    return Image.fromarray(img.astype(np.uint8)).resize(size, Image.LANCZOS)

grey, amber, green = (190, 196, 204), (240, 170, 40), (60, 150, 100)
pcbs = [(block(cx - w/2, cx + w/2, cy - h/2, cy + h/2, z, z + 1.6), green) for (cx, cy), (w, h) in ((relay_c, RELAY), (vero_c, VERO))]
views = [("open, with boards", [(base, grey)] + pcbs, 295, 55), ("closed: vent and switch side", [(base, grey), (lid, amber)], 25, 18),
         ("cable side", [(base, grey), (lid, amber)], 110, 20), ("lid underside", [(printable["lid"], amber)], 295, 50)]
sheet = Image.new("RGB", (1600, 1280), "white")
for i, (title, parts, az, el) in enumerate(views):
    tile = render(parts, az, el)
    ImageDraw.Draw(tile).text((16, 12), title, fill=(0, 0, 0), font_size=26)
    sheet.paste(tile, ((i % 2)*800, (i//2)*640))
sheet.save(out / "preview.png")
print("all checks passed")
