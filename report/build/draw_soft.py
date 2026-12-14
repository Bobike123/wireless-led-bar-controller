"""Software sheets S-01 (architecture), S-02 (states), S-03 (phone and box protocol), S-04 (relay output timing),
S-05 (firmware flow), S-06 (phone app flow), S-07 (who may use the box).
Drawn by hand from firmware/ledbar/ (ledbar.ino, gate.h, logic.h, http.h) and app/src/ledbar/bt/Main.java: change those,
change these. Constants are read from the sources so a changed number shows up here. No CAD needed."""
import math, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from sheet import Sheet, THIN, THICK

FW = Path(__file__).resolve().parents[2] / "firmware" / "ledbar"
OUT = Path(__file__).resolve().parents[1] / "drawings"
N = 7
def const(file, name):
    return int(re.search(rf"\b{name}\s*=\s*(\d+)", (FW / file).read_text()).group(1))
UP, RESET = const("logic.h", "UP_WAIT_MS"), const("logic.h", "BAR_RESET_MS")
DOG = const("ledbar.ino", "WATCHDOG_MS")
MAX_DEV, TRIES, LOCK = const("gate.h", "MAX_DEV"), const("gate.h", "MAX_TRIES"), const("gate.h", "LOCK_MS")

def new(n, title):
    return Sheet(f"BOX-S-0{n}", title, "NTS", sheet=(n, N), dims=False, notes=["Source: firmware/ledbar/ and app/. Flow drawings, not to scale."])

def save(sh, n):
    (OUT / f"BOX-S-0{n}.svg").write_text(sh.svg()); print(f"wrote S-0{n}")

def box(sh, x, y, w, h, title, *lines, dash=None):
    sh.rect(x, y, w, h, THICK, dash=dash)
    sh.text(x + w/2, y + 5.2, title, 3.0, "middle", "bold")
    for i, t in enumerate(lines):
        sh.text(x + w/2, y + 10 + i*3.9, t, 2.3, "middle")

def arrow(sh, pts, label="", lx=None, ly=None, anchor="middle"):
    sh.poly(pts, 0.35, close=False)
    (x0, y0), (x1, y1) = pts[-2], pts[-1]
    import math
    sh.arrow(x1, y1, math.atan2(y1 - y0, x1 - x0), 2.4)
    if label:
        sh.text(lx, ly, label, 2.3, anchor)

def s01():
    sh = new(1, "Software architecture")
    sh.rect(24, 22, 82, 132, THIN, dash="8 1.5 1.2 1.5"); sh.text(27, 27, "Android app (app/)", 2.6, weight="bold")
    box(sh, 30, 32, 70, 36, "Screens (Java)", "hold to connect, 4-digit code,", "settings for the owner", "no Gradle, no libraries")
    box(sh, 30, 82, 70, 30, "WebView", "the box's own switch page", "+ bt.js: fetch() over Bluetooth")
    box(sh, 30, 124, 70, 24, "Info pages", "offline drawings")
    sh.rect(132, 22, 154, 132, THIN, dash="8 1.5 1.2 1.5"); sh.text(135, 27, "ESP32-C3 firmware (firmware/ledbar/)", 2.6, weight="bold")
    box(sh, 140, 32, 62, 32, "ledbar.ino", "Bluetooth, Wi-Fi, updates", "saved settings, watchdog,", "status LED")
    box(sh, 216, 32, 62, 32, "gate.h", "who may use it: code,", "lockout, phone list", "pure C++")
    box(sh, 140, 80, 62, 32, "http.h + page.h", "small web server", "and the switch page", "never blocks")
    box(sh, 216, 80, 62, 32, "logic.h", "one state: OFF, NORMAL,", "OFFROAD. All the rules.", "pure C++")
    box(sh, 140, 124, 62, 24, "Relay pins", "GPIO3, 4, 5; LED GPIO10")
    box(sh, 216, 124, 62, 24, "check/", "laptop tests", dash="3 1.5")
    arrow(sh, [(100, 48), (140, 48)], "Bluetooth LE", 119, 46)
    arrow(sh, [(100, 97), (140, 97)], "Wi-Fi + HTTP", 119, 95)
    sh.text(119, 101, "(optional)", 2.3, "middle")
    arrow(sh, [(202, 46), (216, 46)], "may I?", 209, 44)
    arrow(sh, [(202, 60), (209, 60), (209, 86), (216, 86)], "command()", 210, 74, "start")
    arrow(sh, [(202, 96), (216, 96)])
    arrow(sh, [(216, 106), (209, 106), (209, 136), (202, 136)], "writePins()", 210, 122, "start")
    save(sh, 1)

def state(sh, x, y, name, *lines):
    sh.add(f'<rect x="{x}" y="{y}" width="58" height="34" rx="6" fill="white" stroke="#000" stroke-width="0.5"/>')
    sh.text(x + 29, y + 8, name, 4.0, "middle", "bold")
    for i, t in enumerate(lines):
        sh.text(x + 29, y + 15 + i*4.2, t, 2.4, "middle")

def s02():
    sh = new(2, "State diagram")
    state(sh, 30, 62, "OFF", "all relay pins low", "bar dark", "crash or brownout ends here")
    state(sh, 124, 62, "NORMAL", "GPIO3, 4 high; 5 low", "white position light", "high beam = Legal")
    state(sh, 218, 62, "OFFROAD", "GPIO3, 4, 5 high", "amber position light", "high beam = Boost")
    sh.circle(20, 79, 1.8, 0.35, "#000"); arrow(sh, [(22, 79), (30, 79)])
    arrow(sh, [(88, 70), (124, 70)], "Power on", 106, 68)
    arrow(sh, [(124, 88), (88, 88)], "Power off", 106, 86)
    arrow(sh, [(182, 70), (218, 70)], "Off-road on", 200, 68)
    arrow(sh, [(218, 88), (182, 88)], "Off-road off", 200, 86)
    arrow(sh, [(247, 62), (247, 44), (59, 44), (59, 62)], "Power off (from OFFROAD)", 153, 42)
    rules = [f"Going up: one step at a time, {UP} ms apart, with the current boot ID and counter. Going down: never delayed.",
             "At power-on the box steps up to the state the owner chose (Off unless changed). After a crash it stays Off.",
             f"A phone leaving changes nothing. Watchdog {DOG/1000:g} s. Status LED: solid = running, fast flash = fault."]
    for i, t in enumerate(rules):
        sh.text(30, 120 + i*6, t, 2.8)
    save(sh, 2)

def s03():
    sh = new(3, "Phone and box protocol")
    def lanes(px, bx, title):
        sh.text((px + bx)/2, 20, title, 3.2, "middle", "bold")
        box(sh, px - 16, 23, 32, 9, "Phone"); box(sh, bx - 16, 23, 32, 9, "Box")
        sh.line(px, 32, px, 154, THIN, "3 1.5"); sh.line(bx, 32, bx, 154, THIN, "3 1.5")
        def msg(y, text, right=True):
            a, b = (px, bx) if right else (bx, px)
            arrow(sh, [(a, y), (b, y)], text, (px + bx)/2, y - 1.4)
        return msg
    m = lanes(44, 144, "Bluetooth LE (main link)")
    m(42, "connect, pair (encrypted)"); m(54, "write  p <code> <name>"); m(62, "read"); m(70, "<boot> <state> <n> <owner> <link>", False)
    m(84, "write  <want> <boot> <n>"); m(92, "read"); m(100, "new state line", False)
    m(114, "owner: settings (d c o b k f n w a)"); m(122, "read phone list"); m(130, "names, blocked, online", False)
    m(144, "not let in: code | wait | blocked", False)
    m = lanes(180, 270, "Wi-Fi (optional, switching only)")
    m(42, "join ledbar (WPA2)"); m(54, "GET /"); m(62, "200 the switch page", False)
    m(76, "GET /s  every 0.4 s"); m(84, "<boot> <state> <n>", False)
    m(98, "POST /set?s=1&b=..&n=.."); m(106, "200 accepted", False)
    m(120, "POST with an old counter"); m(128, "409 refused", False)
    m(142, "POST /set?s=0  (Power off)"); m(150, "200 always", False)
    save(sh, 3)

def s04():
    sh = new(4, "Relay output timing")
    x0, k = 70, 0.040                                              # 1 ms = 0.040 mm
    t = lambda ms: x0 + ms*k
    T_ON, T_OFF_ROAD, T_BACK, END = 500, 1500, 2900, 5000
    def wave(y, name, spans):
        sh.text(28, y - 2, name, 2.8, weight="bold")
        pts = [(t(0), y)]
        for a, b in spans:
            pts += [(t(a), y), (t(a), y - 9), (t(b), y - 9)] + ([(t(b), y)] if b < END else [])
        if spans[-1][1] < END: pts.append((t(END), y))   # a signal still high at the right edge stays high
        sh.poly(pts, 0.5, close=False)
    sh.text(28, 34, "State", 2.8, weight="bold")
    for a, b, n in ((0, T_ON, "OFF"), (T_ON, T_OFF_ROAD, "NORMAL"), (T_OFF_ROAD, T_BACK, "OFFROAD"), (T_BACK, END, "NORMAL")):
        sh.rect(t(a), 28, (b - a)*k, 9, THIN); sh.text(t((a + b)/2), 34, n, 2.4, "middle")
    wave(56, "GPIO3 high beam", [(T_ON, END)])
    wave(76, "GPIO4 Power", [(T_ON, T_BACK), (T_BACK + RESET, END)])
    wave(96, "GPIO5 Off-road", [(T_OFF_ROAD, T_BACK)])
    sh.text(28, 112, "Position light", 2.8, weight="bold")
    for a, b, n in ((T_ON, T_OFF_ROAD, "white"), (T_OFF_ROAD, T_BACK, "amber"), (T_BACK, T_BACK + RESET, "dark"), (T_BACK + RESET, END, "white")):
        sh.rect(t(a), 106, (b - a)*k, 9, THIN, fill="#ffd27a" if n == "amber" else "white"); sh.text(t((a + b)/2), 112, n, 2.4, "middle")
    for ms in (T_ON, T_OFF_ROAD, T_BACK, T_BACK + RESET):
        sh.line(t(ms), 38, t(ms), 120, THIN, "1 1", "#666")
    sh.dim((t(T_BACK), 120), (t(T_BACK + RESET), 120), 6, f"{RESET} ms", side=1)
    sh.text(28, 142, "The bar stays amber until its position power is cut, so leaving Off-road drops GPIO4 for a moment.", 2.8)
    sh.text(28, 148, "GPIO3 follows the chosen state, so the high beam never blinks during that pause.", 2.8)
    save(sh, 4)

def node(sh, cx, y, text, kind="step", w=62):
    """One flowchart node with its top at y; returns its bottom. kind: step, ask (diamond) or end (rounded)."""
    lines = text.split("\n")
    h = 5 + 4*len(lines) if kind != "ask" else 8 + 4*len(lines)
    if kind == "ask":
        sh.poly([(cx, y), (cx + w/2, y + h/2), (cx, y + h), (cx - w/2, y + h/2)], THICK)
    else:
        sh.add(f'<rect x="{cx - w/2}" y="{y}" width="{w}" height="{h}" rx="{h/2 if kind == "end" else 0}" fill="white" stroke="#000" stroke-width="0.35"/>')
    for i, t in enumerate(lines):
        sh.text(cx, y + h/2 + (i - (len(lines) - 1)/2)*4 + 1, t, 2.5, "middle")
    return y + h

def down(sh, cx, y0, y1, label=""):
    arrow(sh, [(cx, y0), (cx, y1)], label, cx + 2, (y0 + y1)/2 + 1, "start")

def chain(sh, cx, y, steps, gap=4, w=62):
    for i, (text, kind) in enumerate(steps):
        y = node(sh, cx, y, text, kind, w)
        if i < len(steps) - 1:
            down(sh, cx, y, y + gap); y += gap
    return y

def s05():
    sh = new(5, "Firmware flow")
    sh.text(70, 20, "Start and main loop (ledbar.ino)", 3.2, "middle", "bold")
    end = chain(sh, 70, 24, [("Power on", "end"), ("Relay pins low", "step"), ("Load saved settings", "step"),
        ("Start Bluetooth, watchdog", "step"), ("Wi-Fi on or off, as chosen", "step"), ("Serve Wi-Fi requests", "step"),
        ("Fault: state OFF", "step"), ("Write relay pins and LED", "step"), ("Feed watchdog", "step")])
    top = 24 + 4*9 + 4*4                                      # the fifth node, where the loop starts
    arrow(sh, [(39, end - 4.5), (32, end - 4.5), (32, top + 4.5), (39, top + 4.5)], "loop", 30, (end + top)/2, "end")
    sh.text(200, 20, "A request to switch (logic.h command)", 3.2, "middle", "bold")
    y = node(sh, 180, 24, "Bluetooth write\nor POST /set", "end", 56); down(sh, 180, y, y + 6); y += 6
    ask = [("Power off?", "yes"), ("Boot ID and\ncounter match?", "no"), ("Going up?", "no"), (f"One step and\n{UP} ms since last change?", "no")]
    rows = []
    for i, (q, side) in enumerate(ask):
        b = node(sh, 180, y, q, "ask", 70); rows.append(((y + b)/2, side)); y = b
        down(sh, 180, y, y + 7, "yes" if i in (1, 3) else "no"); y += 7
    node(sh, 180, y, "Accept: new state", "end", 56)
    ax = 250
    for i, (my, label) in enumerate(rows):
        if i in (0, 2):                                        # "yes, off" and "no, not up" accept at once
            arrow(sh, [(215, my), (ax, my), (ax, y + 4.5), (208, y + 4.5)], "yes" if i == 0 else "no", 218, my - 1.2, "start")
    for i in (1, 3):
        my = rows[i][0]
        arrow(sh, [(145, my), (132, my)], "no", 142, my - 1.2, "end")
        node(sh, 120, my - 4.5, "Refuse", "end", 24)
    save(sh, 5)

def s06():
    sh = new(6, "Phone app flow")
    y = chain(sh, 100, 20, [("Open Led bar", "end"), ("Hold to connect\n(by itself once it has been let in)", "step")], 5, 70)
    down(sh, 100, y, y + 5); y += 5
    b = node(sh, 100, y, "Box's link is Wi-Fi?", "ask", 70); ya = (y + b)/2
    arrow(sh, [(135, ya), (170, ya)], "yes", 138, ya - 1.2, "start")
    chain(sh, 210, ya - 4.5, [("Join ledbar", "step"), ("Load http://192.168.4.1", "step"), ("Switch page\n(switching only)", "end")], 6, 66)
    down(sh, 100, b, b + 6, "no (Bluetooth)"); y = b + 6
    y = chain(sh, 100, y, [("Scan for the box, connect, pair", "step"), ("Send the saved code,\nor ask for it", "step")], 5, 70)
    down(sh, 100, y, y + 5); y += 5
    b = node(sh, 100, y, "Let in?", "ask", 46); ya = (y + b)/2
    arrow(sh, [(77, ya), (58, ya)], "no", 74, ya - 1.2, "end")
    node(sh, 42, ya - 7, "Ask again, wait,\nor stop (blocked)", "end", 32)
    down(sh, 100, b, b + 5, "yes"); y = b + 5
    node(sh, 100, y, "Switch page + Settings\nlink lost: reconnect", "end", 70)
    save(sh, 6)

def s07():
    sh = new(7, "Who may use the box (Bluetooth)")
    y = node(sh, 100, 20, "p <code> <name> from a paired phone", "end", 80); down(sh, 100, y, y + 5); y += 5
    asks = [("Locked out?", "yes", "Answer: wait", 0), ("Code right?", "no", f"Count it. {TRIES} wrong:\nlocked {LOCK//1000} s", 0),
            ("New phone and\nlist closed or full?", "yes", "Answer: closed\nor full", 0), ("Blocked by the owner?", "yes", "Answer: blocked", 0)]
    for i, (q, bad, what, _) in enumerate(asks):
        b = node(sh, 100, y, q, "ask", 76); my = (y + b)/2
        arrow(sh, [(138, my), (170, my)], bad, 141, my - 1.2, "start")
        node(sh, 200, my - (7 if "\n" in what else 4.5), what, "end", 60)
        down(sh, 100, b, b + 6, "no" if bad == "yes" else "yes"); y = b + 6
    node(sh, 100, y, "In", "end", 40)
    sh.text(236, 40, "Rules", 3.0, weight="bold")
    for i, t in enumerate(["The first phone in is the owner.", f"Up to {MAX_DEV} phones.", "Only the owner changes settings.", "Blocking works at once.",
                           "Wi-Fi: password only,", "switching only."]):
        sh.text(236, 47 + i*5.4, t, 2.5)
    save(sh, 7)

if __name__ == "__main__":
    for w in (sys.argv[1:] or ["s01", "s02", "s03", "s04", "s05", "s06", "s07"]):
        globals()[w]()
