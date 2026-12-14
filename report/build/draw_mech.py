"""Mechanical drawing sheets M-01..M-07 for the box, generated from the CAD model (model.py -> box.py head).
Run with the scratchpad venv:  python draw_mech.py [m01 ...]   -> ../drawings/BOX-M-xx.svg
First-angle projection (ISO 5456-2); sections are labelled by cutting-plane lines on the plan (ISO 128-40)
and hatched at 45 degrees (ISO 128-50). Adjacent parts (boards) are thin double-dash chain envelopes (ISO 128-20)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
import model as M
import views as W
from sheet import Sheet, THIN, THICK, num

B = M.B
OUT = Path(__file__).resolve().parents[1] / "drawings"
OUT.mkdir(exist_ok=True)
BASE, LID = B["base"], B["lid"]
FLOOR, TOP, IH, IX, IY, OX, OY = B["FLOOR"], B["TOP"], B["IH"], B["IX"], B["IY"], B["OX"], B["OY"]
rx, ry = B["relay_c"]; vx, vy = B["vero_c"]
S1_Y, VENT_Y = B["S1_Y"], B["VENT_Y"]

class Frame:
    """Places a View on a Sheet at scale s with its bounding-box centre at sheet (cx, cy); .p(u, v) maps view coords to the sheet."""
    def __init__(self, sh, v, s, cx, cy, **kw):
        u0, v0, u1, v1 = v.bounds
        self.sh, self.v, self.s = sh, v, s
        self.ox, self.oy = cx - s*(u0 + u1)/2, cy + s*(v0 + v1)/2
        W.draw_view(sh, v, self.ox, self.oy, s, **kw)
    def p(self, u, w):
        return (self.ox + self.s*u, self.oy - self.s*w)
    def dim(self, a, b, off, text=None, **kw):
        L = np.hypot(b[0] - a[0], b[1] - a[1])
        self.sh.dim(self.p(*a), self.p(*b), off, text or num(L), side=-1, **kw)
    def centre_h(self, w, u0, u1, ext=3):
        (x0, y), (x1, _) = self.p(u0, w), self.p(u1, w)
        self.sh.centre(x0 - ext, y, x1 + ext, y)
    def centre_v(self, u, w0, w1, ext=3):
        (x, y0), (_, y1) = self.p(u, w0), self.p(u, w1)
        self.sh.centre(x, y0 + ext, x, y1 - ext)
    def label(self, u, w, text, dy=-3, size=3.2, anchor="middle", weight="bold"):
        x, y = self.p(u, w)
        self.sh.text(x, y + dy, text, size, anchor, weight)
    def env(self, u0, w0, u1, w1, dash="3 1 .6 1 .6 1"):
        (x0, y0), (x1, y1) = self.p(u0, w1), self.p(u1, w0)
        self.sh.rect(x0, y0, x1 - x0, y1 - y0, THIN, dash=dash)
    def overall(self, off=-7):
        u0, v0, u1, v1 = self.v.bounds
        self.dim((u0, v0), (u1, v0), off); self.dim((u1, v0), (u1, v1), off)

def caption(sh, x, y, text, size=3.6):
    sh.text(x, y, text, size, "middle", weight="bold")

def cut_line(sh, fr, a, b, letter, look):
    """Cutting-plane line on a plan: thin chain, thick ends, arrows along `look` (model unit vector), letters at both ends."""
    pa, pb = np.array(fr.p(*a)), np.array(fr.p(*b))
    d = pb - pa; d /= np.hypot(*d)
    sh.line(*pa, *pb, THIN, dash="8 1.5 1.2 1.5")
    ax = np.array([look[0], -look[1]])*6.0                          # model +y is sheet -y
    for q, sgn in ((pa, 1), (pb, -1)):
        sh.line(*q, *(q + d*sgn*5), THICK*1.6)
        sh.line(*q, *(q + ax), THIN); sh.arrow(*(q + ax), np.arctan2(ax[1], ax[0]))
        sh.text(*(q + ax*1.6 + np.array([0, 1.4])), letter, 4.0, "middle", weight="bold")

def save(sh, name):
    (OUT / f"{name}.svg").write_text(sh.svg())
    print("wrote", name)

# ------------------------------------------------------------------ M-01 base plan and board layout
def m01():
    sh = Sheet("BOX-M-01", "Base - plan and board layout", "1:1", sheet=(1, 7),
               notes=["Thin double-dash rectangles = adjacent boards, not part of the base.",
                      "Floor engravings (0.4 deep, under the boards) are not drawn."])
    v = W.render([("base", BASE)], W.V.plan, mask=M.FLOOR_EGGS)
    fr = Frame(sh, v, 1.0, 150, 85)
    fr.env(rx - 36.5, ry - 25, rx + 36.5, ry + 25)
    fr.env(vx - 50.8, vy - 16.51, vx + 50.8, vy + 16.51)
    fr.label(rx, ry + 27.5, "relay board 73 x 50", -0.5, 2.6, weight="normal")
    fr.label(vx, vy - 18.5, "veroboard 101.6 x 33.02 (40 x 13 holes)", 2.5, 2.6, weight="normal")
    fr.centre_h(0, -66, 66, 6); fr.centre_v(0, -66, 63, 6)
    x, y = fr.p(0, 0); sh.circle(x, y, 1.2, THIN); sh.text(x + 1.8, y - 1.5, "0,0", 2.6)
    fr.overall(-9)
    cut_line(sh, fr, (-66, -47.2), (66, -47.2), "A", (0, 1))
    cut_line(sh, fr, (-30, S1_Y), (66, S1_Y), "B", (0, 1))
    cut_line(sh, fr, (B["WIRE_X"][2], -66), (B["WIRE_X"][2], 64), "C", (1, 0))
    cut_line(sh, fr, (-30, VENT_Y), (66, VENT_Y), "D", (0, 1))
    cut_line(sh, fr, (B["LED_X"], -66), (B["LED_X"], -30), "E", (1, 0))
    caption(sh, 150, 166.5, "PLAN (base, seen from above)")
    save(sh, "BOX-M-01")

# ------------------------------------------------------------------ M-02 base elevations
def m02():
    sh = Sheet("BOX-M-02", "Base - four elevations", "1:1", sheet=(2, 7),
               notes=["Front = seen from -Y (LED wall). Rear = from +Y (cable wall). Right = from +X (S1 and vent wall). Left = from -X."])
    spec = [("FRONT (from -Y)", W.V.front, 90, 52), ("RIGHT (from +X)", W.V.right, 222, 52),
            ("REAR (from +Y)", W.V.rear, 90, 118), ("LEFT (from -X)", W.V.left, 222, 118)]
    for name, vw, cx, cy in spec:
        fr = Frame(sh, W.render([("base", BASE)], vw), 1.0, cx, cy)
        fr.overall(-7)
        sh.text(cx - 45, cy - 26, name, 3.4, weight="bold")
    save(sh, "BOX-M-02")

# ------------------------------------------------------------------ section helpers
def sec_xz(sh, y, cx, cy, letter, parts=None, view=None):
    """XZ section at world y, looked at from -Y (keeps y >= cut)."""
    v = W.render(parts or [("base", BASE)], W.V.front, cut=-y)
    fr = Frame(sh, v, 1.0, cx, cy)
    fr.overall(-7)
    x, y = fr.p(fr.v.bounds[0], fr.v.bounds[3]); sh.text(x, y - 3, f"SECTION {letter}-{letter}", 3.6, weight="bold")
    return fr

def sec_yz(sh, x, cx, cy, letter, parts=None):
    """YZ section at world x, looked at from +X (keeps x <= cut)."""
    v = W.render(parts or [("base", BASE)], W.V.right, cut=x)
    fr = Frame(sh, v, 1.0, cx, cy)
    fr.overall(-7)
    x, y = fr.p(fr.v.bounds[0], fr.v.bounds[3]); sh.text(x, y - 3, f"SECTION {letter}-{letter}", 3.6, weight="bold")
    return fr

def m03():
    sh = Sheet("BOX-M-03", "Base - sections A-A and B-B", "1:1", sheet=(3, 7),
               notes=["A-A at y = -47.2 through the veroboard screw posts.", f"B-B at y = {S1_Y:.2f} through the S1 switch hole (+X wall)."])
    fa = sec_xz(sh, -47.2, 150, 55, "A")
    fb = sec_xz(sh, S1_Y, 150, 125, "B")
    zc = B["S1_Z"]                                   # box.py heights are above the OUTSIDE underside
    fb.dim((OX/2, zc - 3.2), (OX/2, zc + 3.2), -9, "O6.4", inside=False)
    fb.label(-IX/2 + 2, FLOOR + IH - 6, "S1 hole centre z = %s" % num(zc), 0, 2.6, "start", "normal")
    save(sh, "BOX-M-03")

def m04():
    sh = Sheet("BOX-M-04", "Base - sections C-C, D-D, E-E", "1:1", sheet=(4, 7),
               notes=[f"C-C at x = {B['WIRE_X'][2]} through cable hole 7 (+Y wall at the right).",
                      f"D-D at y = {VENT_Y:.2f} through the printed hood vent (+X wall).",
                      f"E-E at x = {B['LED_X']} through the status LED hole (-Y wall at the left)."])
    fc = sec_yz(sh, B["WIRE_X"][2], 150, 36, "C")
    fc.dim((OY/2, B["WIRE_Z"] - 1.9), (OY/2, B["WIRE_Z"] + 1.9), -9, "O3.8", inside=False)
    sec_xz(sh, VENT_Y, 150, 86, "D")
    fe = sec_yz(sh, B["LED_X"], 150, 136, "E")
    fe.dim((-OY/2, B["LED_Z"] - 2), (-OY/2, B["LED_Z"] + 2), 9, "O4.0 (drill 4.6)", inside=False)
    save(sh, "BOX-M-04")

# ------------------------------------------------------------------ lid
def m05():
    sh = Sheet("BOX-M-05", "Lid - top and underside", "1:2", sheet=(5, 7),
               notes=["Underside seen from below (bottom view).", "Dashed rectangle: car-silhouette relief (1.2-4.0 deep, 76.8 x 67.2 envelope).",
                      "Chain rectangle: text engravings, 0.4 deep. Neither is drawn in detail."])
    s = 0.5
    car, eggs = M.CAR_RECT, M.LID_EGGS
    ft = Frame(sh, W.render([("lid", LID)], W.V.plan, mask=[car] + eggs), s, 90, 85)
    caption(sh, 90, 85 + 47, "TOP (from above)")
    flip = lambda r: (r[0], -r[3], r[2], -r[1])
    fb = Frame(sh, W.render([("lid", LID)], W.V.bottom, mask=[flip(car)] + [flip(e) for e in eggs]), s, 215, 85)
    x0, y0 = fb.p(*flip(car)[:2]); x1, y1 = fb.p(*flip(car)[2:])
    sh.rect(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0), THIN, dash="4 1.5")
    for e in eggs:
        a, b, c, d = flip(e)
        x0, y0 = fb.p(a, b); x1, y1 = fb.p(c, d)
        sh.rect(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0), THIN, dash="8 1.5 1.2 1.5")
    caption(sh, 215, 85 + 47, "UNDERSIDE (from below)")
    ft.overall(-6); fb.overall(-6)
    save(sh, "BOX-M-05")

def m06():
    sh = Sheet("BOX-M-06", "Lid - sections F-F, G-G, H-H", "1:1", sheet=(6, 7),
               notes=["Lid in the assembled position (skirt down); printed top-face down.",
                      "F-F at y = -30 (veroboard half). G-G at y = 20 through the car relief.", "H-H at x = 45, seen from +X."])
    sec_xz(sh, -30, 150, 38, "F", [("lid", LID)])
    sec_xz(sh, 20, 150, 88, "G", [("lid", LID)])
    sec_yz(sh, 45, 150, 138, "H", [("lid", LID)])
    save(sh, "BOX-M-06")

# ------------------------------------------------------------------ assembly Z stack
def m07():
    sh = Sheet("BOX-M-07", "Box - assembly section and height stack", "1:1", sheet=(7, 7),
               notes=["Section at x = %s, base + lid, seen from +X. Boards are envelopes (chain line)." % num(rx),
                      "Relay 17 and LM2596 14 high: measured with a caliper."])
    v = W.render([("base", BASE), ("lid", LID)], W.V.right, cut=rx)
    fr = Frame(sh, v, 1.0, 160, 70)
    sd = B["STAND_H"]
    fr.env(ry - 25, FLOOR + sd, ry + 25, FLOOR + sd + B["RELAY_H"])
    fr.env(vy - 16.51, FLOOR + sd, vy + 16.51, FLOOR + sd + 2)
    fr.env(vy - 12.5, FLOOR + sd + 2, vy + 12.5, FLOOR + sd + 2 + B["LM_SIZE"][2])
    u = -OY/2
    chain = [(0, FLOOR, "floor"), (FLOOR, FLOOR + sd, "standoff"), (FLOOR + sd, FLOOR + sd + B["RELAY_H"], "relay board + relays (caliper 17)"),
             (FLOOR + sd + B["RELAY_H"], TOP - B["LIDRIB_H"], "air gap"), (TOP - B["LIDRIB_H"], TOP, "lid rib")]
    for i, (a, b, t) in enumerate(chain):
        fr.dim((u, a), (u, b), 12 if i < 3 else 19, num(b - a), inside=False, size=2.4)
    fr.dim((u, FLOOR), (u, TOP), 24, "inside " + num(IH), inside=True)
    fr.dim((u, 0), (u, TOP + B["LID_T"]), 36, num(TOP + B["LID_T"]), inside=True)
    caption(sh, 160, 108, "SECTION AT x = %s" % num(rx))
    for i, (a, b, t) in enumerate(chain):
        sh.text(30, 122 + i*4.4, f"{num(b - a):>5}  {t}", 2.8)
    sh.text(30, 122 + 5*4.4, f"{num(TOP + B['LID_T']):>5}  total height base + lid", 2.8, weight="bold")
    save(sh, "BOX-M-07")

if __name__ == "__main__":
    for w in (sys.argv[1:] or ["m01", "m02", "m03", "m04", "m05", "m06", "m07"]):
        globals()[w]()
