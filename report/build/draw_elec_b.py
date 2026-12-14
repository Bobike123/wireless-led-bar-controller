"""Electrical schematic sheets E-01 (block diagram) and E-02 (box schematic); E-03/E-06 are in draw_elec_c.py.
Symbols follow IEC 60617: resistor = rectangle, diode = triangle + bar, zener/TVS = bent bar, LED = diode + arrows,
switch = open contact, earth = three lines. Every pin ends in a net label (no crossing wires); same label = same net.
Content from cad/wiring.py NETS (veroboard holes are on E-04/E-05)."""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from sheet import Sheet, THIN, THICK
OUT = Path(__file__).resolve().parents[1] / "drawings"
LW = 0.35

class S:
    """Schematic helpers on a Sheet (sheet mm)."""
    def __init__(s, sh): s.sh = sh
    def w(s, *pts, lw=LW): s.sh.poly(list(pts), lw, close=False)
    def dot(s, x, y): s.sh.circle(x, y, 0.6, 0.1, "#000")
    def term(s, x, y): s.sh.circle(x, y, 0.8, LW, "white")
    def t(s, x, y, txt, size=2.6, anchor="start", weight="normal", rot=0): s.sh.text(x, y, txt, size, anchor, weight, rot)
    def gnd(s, x, y):                                           # earth symbol, stem arrives from above at (x, y)
        s.w((x, y), (x, y + 2)); s.w((x - 3, y + 2), (x + 3, y + 2)); s.w((x - 2, y + 3.2), (x + 2, y + 3.2)); s.w((x - 1, y + 4.4), (x + 1, y + 4.4))
    def res_v(s, x, y, label):                                  # vertical resistor from (x, y) to (x, y + 11)
        s.w((x, y), (x, y + 1.5)); s.sh.rect(x - 1.5, y + 1.5, 3, 8, LW); s.w((x, y + 9.5), (x, y + 11)); s.t(x + 3, y + 6.3, label, 2.4)
    def diode_v(s, x, y, label, kind="plain"):                  # vertical, anode on top: (x, y) to (x, y + 12)
        s.w((x, y), (x, y + 3)); s.sh.poly([(x - 2, y + 3), (x + 2, y + 3), (x, y + 6.5)], LW, True)
        s.w((x - 2, y + 6.5), (x + 2, y + 6.5)); s.w((x, y + 6.5), (x, y + 12))
        if kind == "zener": s.w((x - 2, y + 6.5), (x - 3, y + 5.5)); s.w((x + 2, y + 6.5), (x + 3, y + 7.5))
        if kind == "led":
            for dy in (4.0, 6.0):
                s.w((x + 3, y + dy), (x + 6, y + dy - 3)); s.sh.arrow(x + 6, y + dy - 3, -0.8, 1.8)
        s.t(x + (8 if kind == "led" else 4.5), y + 7, label, 2.4)
    def block(s, x, y, w, h, title, sub=None, dash=None):
        s.sh.rect(x, y, w, h, THICK, dash=dash); s.t(x + w/2, y + 5, title, 3.0, "middle", "bold")
        if sub: s.t(x + w/2, y + 9, sub, 2.1, "middle")
    def pin(s, x, y, name, label, side):                        # stub 5 mm outside the block edge at x, name inside, net label at the end
        if side == "L":
            s.w((x - 5, y), (x, y)); s.t(x + 1.2, y + 0.8, name, 2.2); s.t(x - 6, y + 0.9, label, 2.3, "end", "bold")
        else:
            s.w((x, y), (x + 5, y)); s.t(x - 1.2, y + 0.8, name, 2.2, "end"); s.t(x + 6, y + 0.9, label, 2.3, "start", "bold")

def save(sh, n): (OUT / f"{n}.svg").write_text(sh.svg()); print("wrote", n)

def e01():
    sh = Sheet("BOX-E-01", "System block diagram", "NTS", sheet=(1, 7), dims=False,
               notes=["Dash-dot frame = the printed box. The two car relays are screwed on its lid.",
                      "Relays rest open: no drive means the bar is dark.", "The ESP32 never carries high-beam or bar current."])
    s = S(sh)
    def link(label, x, y, *pts, anchor="middle"):
        s.w(*pts)
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        sh.arrow(x1, y1, math.atan2(y1 - y0, x1 - x0), 2.2)
        if label: s.t(x, y, label, 2.3, anchor)
    sh.rect(100, 20, 116, 134, THIN, dash="8 1.5 1.2 1.5"); s.t(103, 25, "BOX", 2.8, weight="bold")
    # outside, left
    s.block(28, 30, 50, 16, "Ignition 12 V", "through F3 3 A")
    s.block(28, 68, 50, 18, "Android phone", "app \"Led bar\"")
    s.block(28, 122, 50, 16, "High beam", "through F4 2 A")
    # inside
    s.block(110, 30, 34, 16, "S1 toggle", "box power")
    s.block(170, 30, 36, 16, "LM2596", "12 V to 5.0 V")
    s.block(110, 66, 48, 24, "ESP32-C3", "Bluetooth LE + Wi-Fi AP")
    s.t(134, 82, "status LED", 2.1, "middle")
    s.block(110, 112, 96, 30, "4-channel relay board", None)
    for i, t in enumerate(("CH1: high-beam enable", "CH2: position light on", "CH3: white or amber")):
        s.t(158, 122 + i*5, t, 2.3, "middle")
    # outside, right: the power path
    s.block(228, 22, 52, 16, "Battery", "through F1 20 A")
    s.block(228, 52, 52, 16, "Relay 1 (80 A)", "bar on / off")
    s.block(228, 82, 52, 18, "Relay 2 (40 A)", "Legal or Boost")
    s.block(228, 122, 52, 24, "Light bar", "OSRAM MX500-CB")
    link("12 V", 94, 36, (78, 38), (110, 38))
    link("12 V", 157, 36, (144, 38), (170, 38))
    link("5 V", 190, 57, (188, 46), (188, 76), (158, 76))
    link("", 0, 0, (188, 76), (188, 112)); s.dot(188, 76)
    link("BLE / Wi-Fi", 89, 75, (78, 77), (110, 77))
    link("GPIO3, 4, 5", 136, 103, (134, 90), (134, 112))
    link("", 0, 0, (78, 130), (110, 130))
    link("coil (CH1)", 216, 111, (206, 118), (222, 118), (222, 60), (228, 60), anchor="end")
    link("white / amber (CH2, CH3)", 217, 151, (206, 136), (228, 136))
    s.dot(218, 136); link("amber = Boost", 214, 96, (218, 136), (218, 91), (228, 91), anchor="end")
    link("", 0, 0, (254, 38), (254, 52)); link("", 0, 0, (254, 68), (254, 82))
    link("Legal (F2 15 A) / Boost", 257, 112, (254, 100), (254, 122), anchor="start")
    save(sh, "BOX-E-01")

def e02():
    sh = Sheet("BOX-E-02", "Box schematic (IEC 60617 symbols)", "NTS", sheet=(2, 7), dims=False,
               notes=["Same net label = same net. Ground = box ground: cable 11, back to battery negative.", "D3: 24 V zener (1N4749); a P6KE24A TVS is the better part.", "Set the LM2596 to 5.0 V before U1 goes in.",
                      "R7, R8 = 10 kohm; R9 = 1 kohm. Relay board jumpers: cap across Com + High on every channel."])
    s = S(sh)
    # input: cable 10 -> S1 -> 12V_S ; D3 across
    s.term(32, 32); s.t(32, 26, "cable 10", 2.4, "middle"); s.t(32, 29, "", 2)
    s.w((32, 32), (40, 32)); s.term(40, 32); s.w((40, 32), (50, 28)); s.term(52, 32); s.w((52, 32), (62, 32)); s.t(46, 24, "S1", 2.6, "middle")
    s.t(63, 32.9, "12V_S", 2.4, "start", "bold")
    s.t(32, 49, "12V_S", 2.4, "middle", "bold"); s.diode_v(32, 52, "D3", "zener"); s.gnd(32, 64)
    s.t(32, 87, "", 2)
    # LM2596
    s.block(92, 26, 32, 34, "LM2596", "5.0 V")
    s.pin(92, 40, "IN+", "12V_S", "L"); s.pin(92, 52, "IN-", "GND", "L"); s.pin(124, 40, "OUT+", "5V", "R"); s.pin(124, 52, "OUT-", "GND", "R")
    # ESP32
    s.block(172, 26, 40, 66, "ESP32-C3", "SuperMini U1")
    s.pin(172, 40, "5V", "5V", "L"); s.pin(172, 52, "GND", "GND", "L")
    s.pin(212, 40, "GPIO3", "GPIO3", "R"); s.pin(212, 56, "GPIO4", "GPIO4", "R"); s.pin(212, 72, "GPIO5", "GPIO5", "R"); s.pin(212, 84, "GPIO10", "GPIO10", "R")
    # pull-downs and LED, each a vertical branch with its net label on top
    for x, net, ref in ((40, "GPIO4", "R7"), (80, "GPIO5", "R8")):
        s.t(x, 104, net, 2.4, "middle", "bold"); s.res_v(x, 106, ref + " 10k"); s.gnd(x, 117)
    s.t(120, 104, "GPIO10", 2.4, "middle", "bold"); s.res_v(120, 106, "R9 1k"); s.diode_v(120, 117, "LED1", "led"); s.gnd(120, 129)
    s.t(124, 119, "", 2)
    # relay board
    s.block(242, 26, 22, 96, "K3", None)
    s.t(253, 35, "relay", 2.0, "middle"); s.t(253, 38, "board", 2.0, "middle")
    L = [(48, "DC+", "5V"), (58, "DC-", "GND"), (70, "IN1", "GPIO3"), (80, "IN2", "GPIO4"), (90, "IN3", "GPIO5"), (100, "IN4", "-")]
    for y, n, lab in L:
        if lab == "-":
            s.w((237, y), (242, y)); s.t(243, y + 0.8, n, 2.2); s.t(236, y + 0.9, "unused", 2.2, "end")
        else:
            s.pin(242, y, n, lab, "L")
    R = [(48, "CH1 COM", "cable 12"), (58, "CH1 NO", "cable 9"), (70, "CH2 COM", "12V_S"), (80, "CH2 NO", "CH3C"), (90, "CH3 COM", "CH3C"),
         (100, "CH3 NC", "cable 6"), (110, "CH3 NO", "cable 7")]
    for y, n, lab in R:
        s.pin(264, y, n, lab, "R")
    # key to labels
    s.t(32, 82, "cable 9 = high beam via F4; cable 12 = relay 1 pin 85 (green)", 2.2); s.t(32, 86, "cable 6 = white position, cable 7 = amber position", 2.2)
    s.t(32, 90, "CH3C = CH2 NO joined to CH3 COM", 2.2)
    save(sh, "BOX-E-02")

if __name__ == "__main__":
    for w in (sys.argv[1:] or ["e01", "e02"]):
        globals()[w]()
