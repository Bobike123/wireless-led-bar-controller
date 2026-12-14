"""Electrical drawing sheets E-04 (veroboard plain side), E-05 (copper side), E-07 (internal wiring plan) + wires.json.
All positions come from cad/wiring.py (via model.W): hole(), NETS, WIRES, LM, OTHER, LINKS, CUTS, SCREWS, ESP, relay, pin.
Names on the drawings are the PRINTED veroboard names (model.printed): design row A..M -> X..L, column n -> 57 - n.
Plain-side rule: every part leg and wire enters from the plain side; only the copper side is soldered."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
import model as M
from sheet import Sheet, THIN, THICK, num

B, Wr = M.B, M.W
P = 2.54
ROWS, COLS = Wr["ROWS"], Wr["COLS"]
hole, printed = Wr["hole"], M.printed
vx, vy = Wr["vx"], Wr["vy"]
OUT = Path(__file__).resolve().parents[1] / "drawings"
COL = {"#e0467c": "pink", "#ff7a59": "orange", "#18a874": "green", "#12b5c9": "cyan", "#111111": "black", "#d5dbe2": "white", "#f0a000": "amber", "#8b5cf6": "violet"}
SHOW = {"#d5dbe2": "#9aa3ad"}          # white wire is drawn grey so it shows on white paper

def pname(n):
    """Printed name for a veroboard hole, unchanged for relay/other terminals."""
    return printed(n) if n[0] in ROWS and n[1:].isdigit() else n

# ---------------------------------------------------------------- veroboard views
def vero_sheet(number, title, mirror, sheet_no):
    s = 2.0                                                   # drawing scale 2:1
    sh = Sheet(number, title, "2:1", sheet=(sheet_no, 7),
               notes=["Printed hole names (design names: Table E-6). Board 40 x 13 holes, 101.6 x 33.02, pitch 2.54."] +
                     (["Seen from the COPPER side: mirrored left-right. Solder only here."] if mirror else ["Seen from the PLAIN side: parts and wires enter here."]))
    cx, cy = 153.0, 88.0
    def X(h):                                                 # board hole -> sheet
        x, y = hole(h)
        return (cx - (x - vx)*s if mirror else cx + (x - vx)*s), cy - (y - vy)*s
    sh.rect(cx - 50.8*s, cy - 16.51*s, 101.6*s, 33.02*s, THICK)
    names = [f"{r}{c}" for r in ROWS for c in range(1, COLS + 1)]
    if mirror:                                                # copper strips, broken at the cuts
        for r in ROWS:
            run = []
            for c in range(1, COLS + 1):
                if f"{r}{c}" in Wr["CUTS"]:
                    if len(run) > 1: sh.line(*X(f"{r}{run[0]}"), *X(f"{r}{run[-1]}"), 3.2, color="#d9a066", cap="round")
                    run = []
                else:
                    run.append(c)
            if len(run) > 1: sh.line(*X(f"{r}{run[0]}"), *X(f"{r}{run[-1]}"), 3.2, color="#d9a066", cap="round")
    for h in names:
        x, y = X(h)
        if h in Wr["CUTS"]:
            sh.circle(x, y, 1.3, THIN, "white")
            sh.line(x - 1.1, y - 1.1, x + 1.1, y + 1.1, THICK); sh.line(x - 1.1, y + 1.1, x + 1.1, y - 1.1, THICK)
        elif h in Wr["SCREWS"]:
            sh.circle(x, y, 1.7, THICK, "white")
        else:
            sh.circle(x, y, 0.5, 0.1, "white")
    def lab(h, t=None, dx=1.6, dy=-1.3, size=1.9):
        x, y = X(h)
        sh.text(x + dx, y + dy, t or printed(h), size, "start")
    dot = lambda h, c="#000": sh.circle(*X(h), 1.0, THIN, c)
    if not mirror:
        xs = [X(h)[0] for h in Wr["ESP"]]; ys = [X(h)[1] for h in Wr["ESP"]]
        sh.rect(min(xs) - 3.0, min(ys) - 4.3, (max(xs) - min(xs)) + 6.0, (max(ys) - min(ys)) + 8.6, THIN, dash="3 1 .6 1 .6 1")
        sh.text((min(xs) + max(xs))/2, min(ys) - 5.5, "ESP32-C3 SuperMini (USB end up)", 2.2, "middle")
        lx = [X(h)[0] for h in Wr["LM"]]; ly = [X(h)[1] for h in Wr["LM"]]
        w, hh = 50*s, 25*s
        sh.rect((min(lx) + max(lx))/2 - w/2, (min(ly) + max(ly))/2 - hh/2, w, hh, THIN, dash="3 1 .6 1 .6 1")
        sh.text((min(lx) + max(lx))/2, (min(ly) + max(ly))/2 - hh/2 - 1.2, "LM2596 module (CAD envelope 50 x 25)", 2.2, "middle")
    for h, nm in Wr["ESP"].items():
        dot(h, "#cfe3ff")
        if h.endswith("12") or h.endswith("6"):
            lab(h, f"{printed(h)} {('GPIO' + nm) if nm.isdigit() else nm}", 1.4, 0.6, 1.5) if False else None
    for h, nm in Wr["LM"].items():
        dot(h, "#ffe29a"); lab(h, f"{printed(h)} {nm}", 1.4, 3.1, 1.9)
    for key, (a, b) in Wr["OTHER"].items():
        pa, pb = X(a), X(b)
        sh.line(*pa, *pb, 1.0 if not mirror else THIN, dash=None if not mirror else "1 .8")
        dot(a); dot(b)
        lab(a, f"{key} {printed(a)}", 1.4, 0.6, 2.0); lab(b, printed(b), 1.4, 0.6, 2.0)
    for a, b, note in Wr["LINKS"]:
        pa, pb = X(a), X(b)
        sh.line(*pa, *pb, 1.2 if not mirror else THIN, color="#444", dash=None if not mirror else "1 .8")
        dot(a, "#444"); dot(b, "#444"); lab(a, f"link {printed(a)}", 1.4, 0.6, 2.0); lab(b, printed(b), 1.4, 0.6, 2.0)
    for k, n, c, a, b, via, h in Wr["WIRES"]:
        for e in (a, b):
            if e[0] in ROWS and e[1:].isdigit():
                sh.circle(*X(e), 1.25, THICK, SHOW.get(c, c))
                lab(e, printed(e), 1.6, 3.0, 1.9)
    for r in ROWS:                                            # printed row letters and column numbers
        x, y = X(f"{r}1")
        sh.text(cx + (-1 if not mirror else 1)*(50.8*s + 3.0), y + 0.7, printed(r + "1")[0], 2.2, "middle", weight="bold")
    for c in range(1, COLS + 1):
        sh.text(X(f"A{c}")[0], cy - 16.51*s - 2.0, str(57 - c), 1.7, "middle")
    sh.text(cx, cy + 16.51*s + 9, "Cross = track cut" + (" (copper strip shown as band)" if mirror else " (seen through the board)"), 2.6, "middle")
    return sh

def e04():
    (OUT / "BOX-E-04.svg").write_text(vero_sheet("BOX-E-04", "Veroboard - plain side (component side)", False, 4).svg()); print("wrote E-04")

def e05():
    (OUT / "BOX-E-05.svg").write_text(vero_sheet("BOX-E-05", "Veroboard - copper side (mirrored)", True, 5).svg()); print("wrote E-05")

# ---------------------------------------------------------------- wire lengths
def wire_rows():
    rows = []
    for i, (k, n, c, a, b, via, h) in enumerate(Wr["WIRES"], 1):
        pts = [Wr["where"](a), Wr["approach"](a)] + [(x, y, h) for x, y in via] + [Wr["approach"](b), Wr["where"](b)]
        L = sum(float(np.linalg.norm(np.subtract(p, q))) for p, q in zip(pts, pts[1:]))
        d = Wr["wire_d"](a)
        rows.append(dict(id=f"W{i:02d}", cable=n, colour=COL[c], a=pname(a), b=pname(b), kind="wide 2.0 mm copper (3.0 mm OD)" if d > 2 else "jumper wire",
                         route=round(L), cut=round(L + 35), height=h, pts=pts, c=c))
    return rows

# ---------------------------------------------------------------- E-07 internal wiring plan
def e07():
    rows = wire_rows()
    sh = Sheet("BOX-E-07", "Internal wiring plan (plan view, plain side up)", "1:1", sheet=(7, 7),
               notes=["Routes from cad/wiring.py WIRES: pin, last straight bend, via points at the routing height, pin.",
                      "Cut length = 3-D route + 35 mm slack .", "Fins drawn as 3 mm bars at the guide positions (shape in M-01)."])
    cx, cy = 78.0, 88.0
    X = lambda x, y: (cx + x, cy - y)
    IX, IY = B["IX"], B["IY"]
    sh.rect(*X(-IX/2, IY/2), IX, IY, THICK*1.4)
    rx, ry = B["relay_c"]
    sh.rect(*X(rx - 36.5, ry + 25), 73, 50, THIN, dash="3 1 .6 1 .6 1")
    sh.text(*X(rx - 35.5, ry - 22), "relay board", 2.2)
    sh.rect(*X(vx - 50.8, vy + 16.51), 101.6, 33.02, THIN, dash="3 1 .6 1 .6 1")
    sh.text(*X(vx - 49, vy - 12), "veroboard (plain side up)", 2.2)
    for yy, gx in zip(B["GUIDE_Y"], B["GUIDE_XS"]):
        sh.rect(*X(gx - 7, yy + 1.5), 14, 3, THIN, "#ddd")
    for nme, (x, y) in Wr["relay"].items():
        sh.circle(*X(x, y), 1.0, THIN, "white")
        if any(w[3] == nme or w[4] == nme for w in Wr["WIRES"]):
            xx, yy = X(x, y)
            if nme.startswith("CH"): sh.text(xx - 0.6, yy + 2.0, nme, 1.8, "end", rot=-90)
            else: sh.text(xx - 0.6, yy - 2.0, nme, 1.8, "start", rot=-90)
    for wx in B["WIRE_X"]:
        sh.circle(*X(wx, IY/2), 1.9, THICK, "white")
    for nme in ("S1 tab a", "S1 tab b", "LED a", "LED k"):
        x, y, _ = Wr["pin"][nme]
        sh.circle(*X(x, y), 1.1, THIN, "white"); sh.text(X(x, y)[0] - 2, X(x, y)[1] + 0.7, nme, 1.8, "end")
    for r in rows:
        pts = [(p[0], p[1]) for p in r["pts"]]
        sh.path("M" + "L".join(f"{X(*p)[0]:.2f} {X(*p)[1]:.2f}" for p in pts), 1.1 if "wide" in r["kind"] else 0.6, color=SHOW.get(r["c"], r["c"]))
        mid = pts[len(pts)//2]
        sh.text(X(*mid)[0] + 0.8, X(*mid)[1] - 0.8, r["id"][1:], 2.0, weight="bold")
    tx, ty = 150.0, 18.0
    cols = [(0, "W"), (9, "from"), (30, "to"), (51, "cable"), (62, "colour"), (78, "route"), (91, "cut")]
    for off, t in cols:
        sh.text(tx + off, ty, t, 2.4, weight="bold")
    sh.line(tx - 1, ty + 1.2, tx + 108, ty + 1.2, THIN)
    for i, r in enumerate(rows):
        y = ty + 5.2 + i*5.4
        sh.line(tx - 3.5, y - 1.0, tx - 0.8, y - 1.0, 1.0 if "wide" in r["kind"] else 0.5, color=SHOW.get(r["c"], r["c"]))
        for off, t in zip([0, 9, 30, 51, 62, 78, 91], [r["id"][1:], r["a"], r["b"], str(r["cable"]) if r["cable"] else "-", r["colour"], f"{r['route']}", f"{r['cut']}"]):
            sh.text(tx + off, y, t, 2.3)
    sh.text(tx, ty + 5.2 + len(rows)*5.4 + 3, "Lengths in mm. Route = pin to pin through the vias; cut = route + 35 slack.", 2.1)
    (OUT / "BOX-E-07.svg").write_text(sh.svg()); print("wrote E-07")
    for r in rows:
        r.pop("pts"); r.pop("c")
    (OUT.parent / "build" / "wires.json").write_text(json.dumps(rows, indent=1))

if __name__ == "__main__":
    for w in (sys.argv[1:] or ["e04", "e05", "e07"]):
        globals()[w]()
