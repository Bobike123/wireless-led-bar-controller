#!/usr/bin/env python3
"""Every wire in the engine box, pin to pin. Checks the veroboard netlist: each net connected, none shorted.
Run: python wiring.py (same environment as box.py). mm, box coordinates, z = height above the floor."""
from pathlib import Path

here = Path(__file__).resolve().parent
box = {"__file__": str(here / "box.py")}
exec((here / "box.py").read_text().split("# ---- base ----")[0], box)   # one source for the box numbers
P = 2.54
ROWS = "ABCDEFGHIJKLMN"[:box["VERO_ROWS"]]
COLS = box["VERO_COLS"]
vx, vy = box["vero_c"]
rx, ry = box["relay_c"]

def hole(h):
    """'D16' -> (x, y). Column 1 is left and row A is at the top, seen from the component side as printed; row A is nearest the relay board."""
    return (round(vx + (int(h[1:]) - (COLS + 1)/2)*P, 2), round(vy + ((len(ROWS) - 1)/2 - ROWS.index(h[0]))*P, 2))

# ---- veroboard: strips run left to right along rows ----
# Rows, top to bottom: A ground, B and L screws only, C-J ESP32 pins, D ground (right half), K 5 V (left) / 12 V (right), M status LED anode.
SCREWS = ["B2", f"B{COLS-1}", "L2", f"L{COLS-1}"]
CUTS = [r + "9" for r in "CDEFGHIJ"] + ["K25"]
LINKS = [("K17", "C17", "5 V from LM2596"), ("D15", "A15", "ground to row A")]
ESP = {**{f"{r}12": n for r, n in zip("CDEFGHIJ", ["5V", "GND", "3V3", "4", "3", "2", "1", "0"])},
       **{f"{r}6": n for r, n in zip("CDEFGHIJ", ["5", "6", "7", "8", "9", "10", "20", "21"])}}   # USB toward row A
LM = {"D18": "OUT-", "K18": "OUT+", "D33": "IN-", "K33": "IN+"}   # 15 x 7 holes, checked on the photo
OTHER = {"D3": ("K35", "D35"), "R7": ("F14", "D14"), "R8": ("C4", "A4"), "R9": ("H4", "M4")}   # D3: stripe first; R9 lies flat

# ---- relay board (positions read from the shop pictures, about 2 mm) ----
CH = [-24.5, -8.2, 8.2, 24.5]
TERM_Y, IN_Y = ry + box["RELAY"][1]/2 - .5, ry - box["RELAY"][1]/2 + .5   # wire-entry faces
relay = {f"CH{i+1} {n}": (round(rx + c + d, 2), TERM_Y) for i, c in enumerate(CH) for n, d in (("NC", -5), ("COM", 0), ("NO", 5))}
relay.update({n: (rx + d, IN_Y) for n, d in zip(["DC+", "DC-", "IN1", "IN2", "IN3", "IN4"], [1, 6, 11, 16, 21, 26])})

pin = {n: (*xy, 12.6) for n, xy in relay.items()}
S1_TAB_X = box["OX"]/2 - 18   # MTS-102: wall 2 + nut 1.5 + body 10 + tabs 4.5
pin.update({"S1 tab a": (S1_TAB_X, box["S1_Y"], 13.0), "S1 tab b": (S1_TAB_X, box["S1_Y"] - 4.7, 13.0),
            "LED a": (box["LED_X"] + 1.27, -box["IY"]/2 + 5, box["LED_Z"] - box["FLOOR"]), "LED k": (box["LED_X"] - 1.27, -box["IY"]/2 + 5, box["LED_Z"] - box["FLOOR"])})   # a: long leg
for n, x in zip(["hole 12", "hole 9", "hole 6", "hole 10", "hole 11"], box["WIRE_X"]):
    pin[n] = (x, box["IY"]/2, box["WIRE_Z"] - box["FLOOR"])
# cable 7 (amber, 2026-12-12): 6th hole, drilled by hand 11 mm past the white hole; box.py and the printed base do not have it (no saddle, no eave).
# Order along the wall 12, 9, 6, 7 keeps the high beam, white and amber wires from crossing inside the box.
pin["hole 7"] = (box["WIRE_X"][2] + 11, box["IY"]/2, box["WIRE_Z"] - box["FLOOR"])

PINK, FIVE, GRN, CYAN, BLK, WHITE, AMBER, VIOLET = "#e0467c", "#ff7a59", "#18a874", "#12b5c9", "#111111", "#d5dbe2", "#f0a000", "#8b5cf6"
# (live key, cable number, colour, from, to, via points, routing height)
# Via points are relative to the relay board (r), the veroboard holes (x/y of a hole) or the walls, so they follow the box.
TOP_Y, GAP_Y = ry + box["RELAY"][1]/2, (IN_Y + hole("A1")[1])/2 - 2   # relay top edge; middle of the gap above the veroboard
hx, hy = (lambda h: hole(h)[0]), (lambda h: hole(h)[1])
K = (box["BEND"] - 4)/14                                              # via heights were drawn for a bend of 18 mm
SIDE = box["GUIDE_XS"][0]                                             # right of the relay board, through the top hole of the wire guide fins (box.py GUIDE_*)
WIRES = [
    ("coil", 12, GRN, "hole 12", "CH1 COM", [(rx - 22.5, TOP_Y + 8*K), (rx - 24.5, TOP_Y + 2*K)], 15),
    ("hb", 9, VIOLET, "hole 9", "CH1 NO", [(rx - 10.5, TOP_Y + 15*K), (rx - 19.5, TOP_Y + 9*K)], 25),   # CH1 is a plain switch for high beam, out again on wire 12
    ("wh", 6, WHITE, "hole 6", "CH3 NC", [(rx + 1.5, TOP_Y + 10*K), (rx + 3.2, TOP_Y + 4*K)], 17),
    ("am", 7, AMBER, "hole 7", "CH3 NO", [(rx + 12.5, TOP_Y + 13*K), (rx + 13.2, TOP_Y + 5*K)], 19),
    ("pos", 0, PINK, "CH2 NO", "CH3 COM", [(rx - 3.2, TOP_Y + 1*K), (rx + 8.2, TOP_Y + 1*K)], 21),
    ("p12", 0, PINK, "K36", "CH2 COM", [(hx("K36"), GAP_Y + 2), (SIDE, GAP_Y + 4), (SIDE, TOP_Y + 7*K), (rx - 8.2, TOP_Y + 7*K)], 22),   # height = box.py GUIDE_HOLES "K36"; turns west past the third guide fin, above wire 2
    ("feed", 10, PINK, "hole 10", "S1 tab a", [(box["WIRE_X"][3], box["IY"]/2 - 8), (box["WIRE_X"][3] - 4, box["S1_Y"] + 6)], 20),
    ("p12", 0, PINK, "S1 tab b", "K37", [(hx("K37"), box["S1_Y"] - 12)], 17),
    ("gnd", 11, BLK, "hole 11", "D38", [(box["WIRE_X"][4], box["IY"]/2 - 8), (box["WIRE_X"][4], GAP_Y + 6), (hx("D38"), GAP_Y + 6)], 12),
    ("v5", 0, FIVE, "DC+", "C13", [(rx + 1, IN_Y - 5.5), (hx("C13"), GAP_Y)], 18),
    ("gnd", 0, BLK, "DC-", "D16", [(rx + 6, IN_Y - 5.5), (hx("D16"), GAP_Y)], 16),
    ("g4", 0, GRN, "IN1", "G15", [(rx + 11, IN_Y - 5.5), (hx("G15"), GAP_Y)], 15),
    ("g4", 0, GRN, "IN2", "F16", [(rx + 16, IN_Y - 5.5), (hx("F16") + 1, GAP_Y)], 17),
    ("g5", 0, CYAN, "IN3", "C5", [(rx + 21, IN_Y - 6), (hx("C5") + 2, GAP_Y + 2)], 21),
    ("v5", 0, VIOLET, "M5", "LED a", [(hx("M5"), hy("M5") + 4)], 20),
    ("gnd", 0, BLK, "A5", "LED k", [(hx("A5"), GAP_Y), (hx("A1") + 1.5, GAP_Y), (hx("A1") + 1.5, -box["IY"]/2 + 9)], 15),
]

# wires made from the owner's wide 2.5 mm2 wire (by start end): the six cables and the four that carry relay or 12 V current.
# The rest are jumper wire. box.py sizes its wire check, saddles and guides from these diameters; the page draws them.
WIDE = {"hole 12", "hole 9", "hole 6", "hole 7", "CH2 NO", "K36", "hole 10", "S1 tab b", "hole 11"}
def wire_d(a):
    return box["WIDE_D"] if a in WIDE else box["JUMPER_D"]

def where(n):
    return pin[n] if n in pin else (*hole(n), 7.6)

def approach(n):
    """Last bend before a wire end, so it enters its terminal straight."""
    x, y, z = where(n)
    if n in relay:
        return (x, y + (3 if n.startswith("CH") else -3), z)
    if n.startswith("LED"):
        return (x, y + 3, z)
    if n.startswith("S1"):
        return (x - 4, y, z)
    if n.startswith("hole"):
        return (x, y - 4, z)
    return (x, y, 12.5)

# ---- checks: what is really connected on the copper ----
parent = {}
def find(a):
    parent.setdefault(a, a)
    while parent[a] != a:
        a = parent[a]
    return a
def join(a, b):
    parent[find(a)] = find(b)

for r in ROWS:
    for c in range(1, COLS):
        if f"{r}{c}" not in CUTS and f"{r}{c+1}" not in CUTS:
            join(f"{r}{c}", f"{r}{c+1}")
for a, b, _ in LINKS:
    join(a, b)
join(*[h for h, n in LM.items() if n.endswith("-")])   # inside the LM2596: IN- and OUT- are one
for w in WIRES:
    join(w[3], w[4])

NETS = {
    "12 V": ["S1 tab b", "K33", "K35", "CH2 COM"],
    "high beam": ["hole 9", "CH1 NO"],   # its own net: the assert below proves it shares no copper with ground
    "ground": ["hole 11", "D12", "D18", "D33", "D35", "D14", "A4", "DC-", "A5", "LED k"],
    "5 V": ["K18", "C12", "DC+"],
    "GPIO3": ["G12", "G15", "IN1"],   # high beam (firmware/ledbar/logic.h PIN_BEAM)
    "GPIO4": ["F12", "F14", "IN2"],
    "GPIO5": ["C6", "C4", "IN3"],
    "12 V before S1": ["hole 10", "S1 tab a"],
    "GPIO10": ["H6", "H4"],
    "LED anode": ["M4", "M5", "LED a"],
}
for name, members in NETS.items():
    assert len({find(m) for m in members}) == 1, f"{name} is not connected: { {m: find(m) for m in members} }"
spare = [h for h in ESP if h not in sum(NETS.values(), [])]
roots = [find(m[0]) for m in NETS.values()] + [find(h) for h in spare]
assert len(set(roots)) == len(roots), "short circuit: two nets (or an unused ESP32 pin) share copper"
everything = list(ESP) + list(LM) + [h for v in OTHER.values() for h in v] + [h for l in LINKS for h in l[:2]] \
    + [n for w in WIRES for n in w[3:5] if n not in pin]
for h in everything:
    assert everything.count(h) == 1, f"two legs in hole {h}"
    assert h not in CUTS and h not in SCREWS and h[0] not in "BL", f"hole {h} is cut or reserved"
    assert min(((hole(h)[0]-hole(s)[0])**2 + (hole(h)[1]-hole(s)[1])**2)**.5 for s in SCREWS) > 4, f"{h} is under a screw head"
# every wire stays inside the walls
for k, n, c, a, b, via, h in WIRES:
    for x, y, *_ in [approach(a), *via, approach(b)]:   # the ends may sit in a wall (cable holes)
        assert abs(x) <= box["IX"]/2 - 1 and abs(y) <= box["IY"]/2 - 1, f"wire {a} -> {b} leaves the box at {x:.1f},{y:.1f}"
# only flat parts under the status LED: tall ones (ESP32, LM2596, standing resistors) stay 3 mm clear of its holder
led_zone = (box["LED_X"] - 6, box["LED_X"] + 6, -box["IY"]/2 + 8)
def tall(hs, pad):
    xs, ys = [hole(h)[0] for h in hs], [hole(h)[1] for h in hs]
    return min(xs) - pad[0], max(xs) + pad[0], min(ys) - pad[1]
for name, (x0, x1, y0) in {"ESP32": tall(ESP, (1.4, 2.4)), "LM2596": tall(LM, (2.5, 1.6)), "R7": tall(OTHER["R7"][:1], (1.2, 1.2)), "R8": tall(OTHER["R8"][:1], (1.2, 1.2))}.items():
    assert x1 < led_zone[0] or x0 > led_zone[1] or y0 > led_zone[2] + 3, f"{name} is under the status LED"
lm_x = (hole("D18")[0] + hole("D33")[0])/2   # the biggest LM2596 must miss the ESP32, R7 and the screw heads
assert max(hole(h)[0] for h in ESP) + 1.4 < lm_x - box["LM_SIZE"][0]/2 > hole("F14")[0] + 1.2 and lm_x + box["LM_SIZE"][0]/2 < hole(f"B{COLS-1}")[0] - 3, "the biggest LM2596 hits a neighbour"
assert abs(hole(f"B{COLS-1}")[0] - hole("B2")[0] - box["VERO_HOLES"][0]) < .05 and abs(abs(hole("B2")[1] - hole("L2")[1]) - box["VERO_HOLES"][1]) < .05, "screw holes differ from box.py"

print(f"{len(WIRES)} wires, {len(CUTS)} strip cuts: every net connected, no shorts")
