"""Electrical sheets E-03 (external engine-bay circuit) and E-06 (relay board connections, 2:1).
E-03: fuses F1-F4 and cables 1-14, the same numbers as the tables in build_report.py. E-06: cad/wiring.py relay terminal positions
(read from shop photos, about +-2 mm; the 67 x 44.5 hole spacing is an estimate used for the drawing only)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import model as M
from sheet import Sheet, THIN, THICK
from draw_elec_b import S
B, Wr = M.B, M.W
OUT = Path(__file__).resolve().parents[1] / "drawings"
def save(sh, n): (OUT / f"{n}.svg").write_text(sh.svg()); print("wrote", n)

def fuse(s, x, y, label):                                    # horizontal fuse (x .. x+10), IEC: rectangle with a line through
    s.sh.rect(x, y - 1.8, 10, 3.6, 0.35); s.w((x, y), (x + 10, y)); s.t(x + 5, y - 3, label, 2.4, "middle")
def diode_h(s, x0, x1, y, label):                            # anode left, stripe (cathode) right = relay pin 86 side
    xm = (x0 + x1)/2
    s.w((x0, y), (xm - 3, y)); s.sh.poly([(xm - 3, y - 2), (xm - 3, y + 2), (xm + 1, y)], 0.35, True); s.w((xm + 1, y - 2), (xm + 1, y + 2)); s.w((xm + 1, y), (x1, y))
    s.dot(x0, y); s.dot(x1, y); s.t(xm - 1, y - 3, label, 2.2, "middle")

def neg(s, x, y):
    """Return to battery negative (wire N), drawn as a tag: nothing is grounded to the car body."""
    s.w((x, y), (x, y + 2)); s.w((x - 2.5, y + 2), (x + 2.5, y + 2), lw=0.8); s.t(x, y + 5.4, "B-", 2.3, "middle", "bold")

def e03():
    sh = Sheet("BOX-E-03", "External engine-bay circuit (outside the box)", "NTS", sheet=(3, 7), dims=False,
               notes=["Cable numbers as in the cable table. Relay pins: standard automotive numbering.",
                      "B- = battery negative (cables 13, 8, 11, N). No ground goes to the body.",
                      "Diode band: pin 85 at relay 1, pin 86 at relay 2.", "If the box fails: join cables 9 and 12 = Legal."])
    s = S(sh)
    s.term(30, 40); s.t(30, 34, "Battery +", 2.5, "middle"); s.w((30, 40), (44, 40)); fuse(s, 44, 40, "F1 20 A"); s.w((54, 40), (78, 40)); s.t(66, 38, "1, 2", 2.2, "middle")
    s.block(78, 28, 40, 40, "RELAY 1", "80 A"); s.t(80, 43, "30", 2.2); s.t(116, 43, "87", 2.2, "end"); s.t(86, 66, "85", 2.2, "middle"); s.t(110, 66, "86", 2.2, "middle")
    s.w((118, 40), (148, 40)); s.t(133, 38, "3", 2.2, "middle")
    s.block(148, 28, 50, 48, "RELAY 2", "40 A changeover"); s.t(150, 43, "30", 2.2); s.t(196, 43, "87a", 2.2, "end"); s.t(196, 63, "87", 2.2, "end")
    s.t(154, 74, "85", 2.2, "middle"); s.t(188, 74, "86", 2.2, "middle")
    s.w((198, 40), (208, 40)); fuse(s, 208, 40, "F2 15 A"); s.w((218, 40), (234, 40)); s.t(226, 38, "4 blue", 2.2, "middle")
    s.w((198, 60), (234, 60)); s.t(216, 58, "5 red", 2.2, "middle")
    s.block(234, 28, 40, 90, "LIGHT BAR", "OSRAM MX500-CB")
    for y, n in ((40, "blue (Legal)"), (60, "red (Boost)"), (90, "amber (yellow)"), (100, "white"), (110, "black")):
        s.t(236, y + 0.8, n, 2.2)
    s.w((234, 110), (222, 110)); neg(s, 222, 110); s.t(228, 108, "8", 2.2, "middle")
    # relay 1 coil: 85 fed from high beam through CH1 (cables 9, 12), 86 to battery minus; diode stripe on 85
    s.w((110, 68), (110, 84)); neg(s, 110, 84)
    s.w((86, 68), (86, 126)); s.dot(86, 76); s.dot(110, 76); s.w((86, 76), (96, 76)); s.w((96, 74), (96, 78)); s.sh.poly([(100, 74), (100, 78), (96, 76)], 0.35, True); s.w((100, 76), (110, 76)); s.t(98, 72, "1N4007", 2.2, "middle")
    fuse(s, 44, 108, "F4 2 A"); s.w((44, 108), (40, 108)); s.t(39, 109, "high-beam +", 2.4, "end"); s.w((54, 108), (112, 108), (112, 126)); s.t(70, 106, "9", 2.2, "middle")
    s.w((154, 76), (154, 84)); neg(s, 154, 84); s.w((188, 76), (188, 90)); diode_h(s, 154, 188, 82, "1N4007"); s.t(150, 82, "13", 2.2, "end")
    s.w((160, 126), (160, 90), (234, 90)); s.dot(188, 90); s.t(170, 88, "7", 2.2, "middle"); s.t(192, 85, "14", 2.2)
    s.w((140, 126), (140, 100), (234, 100)); s.t(214, 98, "6", 2.2, "middle")
    s.sh.rect(66, 126, 134, 30, 0.7); s.t(133, 148, "BOX (schematic on E-02)", 3.0, "middle", "bold")
    s.w((76, 126), (76, 120), (70, 120)); fuse(s, 60, 120, "F3 3 A"); s.w((60, 120), (56, 120)); s.t(55, 121, "ignition 12 V", 2.4, "end")
    s.w((180, 126), (180, 118), (192, 118)); neg(s, 192, 118); s.t(186, 116, "11", 2.2, "middle")
    for x, n in ((76, "10"), (86, "12"), (112, "9"), (140, "6"), (160, "7"), (180, "11")):
        s.t(x, 133, n, 2.8, "middle", "bold")
    save(sh, "BOX-E-03")

def e06():
    sh = Sheet("BOX-E-06", "Relay board K3 - connection drawing", "2:1", sheet=(6, 7),
               notes=["Outline 73 x 50 (measured). Terminal positions read from photos, about +-2.", "Seen from above. Jumper cap across Com + High on every channel.", "CH1 is at -X in the box plan."])
    s = S(sh); k = 2.0
    cx, cy = 100.0, 92.0
    rx, ry = B["relay_c"]
    P = lambda x, y: (cx + (x - rx)*k, cy - (y - ry)*k)
    sh.rect(*P(rx - 36.5, ry + 25), 73*k, 50*k, 0.7)
    for dx, dy in ((-33.5, -22.25), (33.5, -22.25), (-33.5, 22.25), (33.5, 22.25)):
        sh.circle(*P(rx + dx, ry + dy), 1.6, 0.35)
    for i, c in enumerate(Wr["CH"]):
        x0, y0 = P(rx + c - 9.55, ry + 7.75 + 1)
        sh.rect(x0, y0, 19.1*k, 15.5*k, 0.18, dash="3 1 .6 1 .6 1"); s.t(x0 + 19.1*k/2, y0 + 15.5*k/2 + 1, f"RELAY {i+1}", 2.4, "middle")
    wired = {n for w in Wr["WIRES"] for n in (w[3], w[4])}
    for n, (x, y) in Wr["relay"].items():
        px, py = P(x, y)
        sh.circle(px, py, 1.6, 0.35, "#ffe29a" if n in wired else "white")
        if n.startswith("CH"): s.t(px, py + 5.2, n.split(" ")[1], 1.9, "middle")
        else: s.t(px, py - 3.0, n, 1.9, "middle")
    for i, c in enumerate(Wr["CH"]):
        s.t(P(rx + c, ry)[0], P(rx + c, ry + 25)[1] - 3, f"CH{i+1}", 2.8, "middle", "bold")
    sh.dim(P(rx - 36.5, ry - 25), P(rx + 36.5, ry - 25), 8, "73", side=1)
    sh.dim(P(rx + 36.5, ry - 25), P(rx + 36.5, ry + 25), 8, "50", side=1)
    tx, ty = 188, 22
    s.t(tx, ty, "Connections", 3.0, weight="bold")
    rows = [("CH1 COM", "cable 12 (relay 1 pin 85)"), ("CH1 NO", "cable 9 (high beam, F4)"), ("CH2 COM", "12 V after S1"), ("CH2 NO", "CH3 COM"),
            ("CH3 NC", "cable 6, white position"), ("CH3 NO", "cable 7, amber position"), ("CH4", "unused"), ("DC+ / DC-", "LM2596 5 V out / ground"),
            ("IN1", "ESP32 GPIO3 (high beam)"), ("IN2", "ESP32 GPIO4 (power)"), ("IN3", "ESP32 GPIO5 (off-road)"), ("IN4", "unused"), ("jumpers", "cap across Com + High, 4x")]
    for i, (a, b) in enumerate(rows):
        s.t(tx, ty + 7 + i*5.4, a, 2.5, weight="bold"); s.t(tx + 24, ty + 7 + i*5.4, b, 2.5)
    s.t(tx, ty + 7 + len(rows)*5.4 + 4, "Terminal order NC, COM, NO per channel is read from", 2.2); s.t(tx, ty + 7 + len(rows)*5.4 + 8, "photos: confirm against the board print before wiring.", 2.2)
    save(sh, "BOX-E-06")

if __name__ == "__main__":
    for w in (sys.argv[1:] or ["e03", "e06"]):
        globals()[w]()
