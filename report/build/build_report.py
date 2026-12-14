"""Builds report/Box-Report.html (and prints Box-Report.pdf with headless Chrome at 100 % scale).
Sizes, nets and hole names come from model.py (cad/box.py, cad/wiring.py); the wire list from build/wires.json
(draw_elec_a.py); drawings are the SVGs in ../drawings. Run the draw_*.py scripts first. Veroboard holes use PRINTED names.
app/tools/info_pages.py reads the drawing_reg titles from this file."""
import json, subprocess, sys
from html import escape as E
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import model as M

B, Wr = M.B, M.W
ROOT = Path(__file__).resolve().parents[1]
wires = json.loads((Path(__file__).parent / "wires.json").read_text())
printed = M.printed
def isHole(n): return isinstance(n, str) and len(n) > 1 and n[0] in "ABCDEFGHIJKLM" and n[1:].isdigit()
def both(n): return printed(n) if isHole(n) else str(n)
n1 = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")

figs = []
def table(tag, caption, head, rows):
    h = "".join(f"<th>{E(c)}</th>" for c in head)
    r = "".join("<tr>" + "".join(f"<td>{E(str(c))}</td>" for c in row) + "</tr>" for row in rows)
    return f'<table><caption>Table {tag}. {E(caption)}</caption><thead><tr>{h}</tr></thead><tbody>{r}</tbody></table>'
drawing_reg = [("BOX-E-01", "System block diagram", "NTS"), ("BOX-E-02", "Box schematic", "NTS"), ("BOX-E-03", "Wiring outside the box", "NTS"), ("BOX-E-04", "Veroboard, plain side", "2:1"),
               ("BOX-E-05", "Veroboard, copper side", "2:1"), ("BOX-E-06", "Relay board connections", "2:1"), ("BOX-E-07", "Internal wiring plan", "1:1"),
               ("BOX-M-01", "Base plan and board layout", "1:1"), ("BOX-M-02", "Base elevations", "1:1"), ("BOX-M-03", "Base sections A-A, B-B", "1:1"), ("BOX-M-04", "Base sections C-C, D-D, E-E", "1:1"),
               ("BOX-M-05", "Lid top and underside", "1:2"), ("BOX-M-06", "Lid sections F-F, G-G, H-H", "1:1"), ("BOX-M-07", "Assembly section and height stack", "1:1"),
               ("BOX-S-01", "Software architecture", "NTS"), ("BOX-S-02", "State diagram", "NTS"), ("BOX-S-03", "Phone and box protocol", "NTS"),
               ("BOX-S-04", "Relay output timing", "NTS"), ("BOX-S-05", "Firmware flow", "NTS"), ("BOX-S-06", "Phone app flow", "NTS"), ("BOX-S-07", "Who may use the box", "NTS")]
titles = {c: t for c, t, _ in drawing_reg}
def sheets(*codes):
    out = ""
    for code in codes:
        figs.append((code, titles[code]))
        out += f'<div class="sheet"><img src="drawings/{code}.svg" alt="{E(titles[code])}"></div>'
    return out

# ---------------------------------------------------------------- electrical content
parts = [("U1", "ESP32-C3 SuperMini in two 8-pin female headers", "Bluetooth, Wi-Fi, relay inputs, status LED"),
         ("U2", "LM2596 step-down module", "12 V down to 5.0 V (set it before anything is connected)"),
         ("K3", "4-channel 5 V relay board (4 x SRD-05VDC-SL-C, 10 A at 30 V DC)", "CH1 high-beam enable, CH2 position light, CH3 white or amber, CH4 spare"),
         ("D3", "24 V zener 1N4749, stripe to 12 V (a P6KE24A TVS is the better part)", "clamps spikes on the 12 V input"),
         ("R7, R8", "10 kohm", "hold relay inputs low while the ESP32 starts"),
         ("R9", "1 kohm", "status LED current"),
         ("R10", "10 kohm, optional", "same job as R7, for the high-beam input (holes R43 to U44)"),
         ("LED1", "red 3 mm LED in a clip holder", "status, front wall"),
         ("S1", "MTS-102 toggle switch", "cuts 12 V to everything in the box"),
         ("-", "veroboard, 40 x 13 holes", "carries U1, U2, D3 and the resistors")]
nets = [(name, ", ".join(both(m) for m in mem)) for name, mem in Wr["NETS"].items()]
def holes(x): return ", ".join(both(i) for i in x)
other = [("Cuts (track cut under the board)", holes(Wr["CUTS"])), ("Links", "; ".join(f"{both(a)} - {both(b)} ({n})" for a, b, n in Wr["LINKS"])),
         ("Screw holes", holes(Wr["SCREWS"])),
         ("LM2596", ", ".join(f"{both(h)} {n}" for h, n in Wr["LM"].items())),
         ("D3 (stripe at the first hole), R7, R8, R9", "; ".join(f"{k}: {both(a)} - {both(b)}" for k, (a, b) in Wr["OTHER"].items())),
         ("ESP32 header, first row (pin names)", ", ".join(f"{both(h)} {n}" for h, n in Wr["ESP"].items() if h.endswith("12"))),
         ("ESP32 header, second row (pin names)", ", ".join(f"{both(h)} {n}" for h, n in Wr["ESP"].items() if h.endswith("6")))]
fuses = [("F1", "20 A", "battery +, within 20 cm", "all bar power", "2.5 mm2 (cables 1, 2, 3, 5)"),
         ("F2", "15 A", "blue wire after relay 2 pin 87a", "Legal mode", "1.5 to 2.5 mm2 (cable 4)"),
         ("F3", "3 A", "ignition 12 V tap", "box, position light, relay 2 coil", "0.75 mm2 (cable 10)"),
         ("F4", "2 A", "high-beam tap", "relay 1 coil", "0.5 to 0.75 mm2 (cable 9)")]
cables = [(1, "Battery +", "F1", "red", "2.5"), (2, "F1", "relay 1 pin 30", "red", "2.5"), (3, "relay 1 pin 87", "relay 2 pin 30", "red", "2.5"),
          (4, "relay 2 pin 87a, F2", "bar blue (Legal)", "small red", "1.5 or more"), (5, "relay 2 pin 87", "bar red (Boost)", "big red", "2.5"),
          (6, "box, CH3 NC", "bar white (white position)", "white", "0.75"), (7, "box, CH3 NO", "bar yellow (amber position)", "black with yellow tape (live)", "0.75"),
          (8, "black joint", "bar black", "big black", "2.5"), (9, "F4 (high-beam tap)", "box, CH1 NO", "violet", "0.5 to 0.75"), (10, "F3 (ignition 12 V)", "box, switch S1", "pink", "0.75"),
          (11, "box ground", "black joint", "black", "1.5"), (12, "box, CH1 COM", "relay 1 pin 85", "green", "0.5"), (13, "relay 2 pin 85", "relay 1 pin 86", "black", "0.5"),
          (14, "cable 7 (amber)", "relay 2 pin 86", "amber", "0.5"), ("N", "relay 1 pin 86 and black joint", "battery -", "black", "as thick as cable 8 or more")]
protect = [("Relays rest open", "no power, reset or broken wire means the bar is dark"), ("R7, R8", "relay inputs stay low while the ESP32 boots"),
           ("CH1 in the high-beam wire", "relay 1 closes only with high beam on AND the box switched on"), ("Relay 2 is a changeover", "Legal and Boost can never be on together"),
           ("D3", "clamps spikes on the box input"), ("1N4007 across both car relay coils", "eats the coil spike (band on pin 85 at relay 1, on pin 86 at relay 2)"),
           ("LM2596 set to 5.0 V", "the ESP32 and relay board never see 12 V"), ("F1 to F4", "one fuse per feed, right at its source")]

# ---------------------------------------------------------------- mechanical content
materials = [("PETG filament", "base and lid", "it lives in an engine bay: PLA goes soft in a hot car, PETG copes. Above about 60-65 C use ASA."),
             ("8 x M3 x 10 screws, 8 x M3 nyloc nuts", "hold the lid on", "screwed in sideways through the lid skirt; nyloc so vibration cannot undo them"),
             ("4 x M3 screws", "veroboard", "into printed posts"), ("4 x M3 x 8 screws", "relay board", "into printed standoffs"),
             ("short screws (6 mm or less), foam tape", "two car relays on the lid", "the lid is 4 mm thick"),
             ("zip ties, 2.5 mm", "lid lugs, wire saddles", "second way to hold the lid and wires"),
             ("zip ties", "four tie-down tabs", "fix the box in the car, no drilling"),
             ("silicone", "lid groove and cable holes", "keeps water out"), ("heat-shrink, ferrules", "wire ends", "no loose strands, no bare joints")]
dims = [("Inside (X x Y x height)", f"{n1(B['IX'])} x {n1(B['IY'])} x {n1(B['IH'])}"), ("Outside, without tabs", f"{n1(B['OX'])} x {n1(B['OY'])}"),
        ("Total height", n1(B["TOP"] + B["LID_T"])), ("Floor / wall / lid plate", f"{n1(B['FLOOR'])} / {n1(B['FWALL'])} / {n1(B['LID_T'])}"),
        ("Base print, with tabs", "130.3 x 126.7 x 35.3"), ("Lid print", "130.7 x 129.7 x 14"), ("Plastic if solid", "base 116 cm3, lid 82 cm3")]
# WIRE_X order is set in cad/box.py: the printed holes carry cables 12, 9, 6, 10, 11 (same order as cad/wiring.py)
feat = [(f"Cable hole {n}", "back wall (+Y)", f"x = {n1(x)}, z = {n1(B['WIRE_Z'])}", f"O{n1(B['WIRE_D'])}") for n, x in zip(["12", "9", "6", "10", "11"], B["WIRE_X"])]
feat += [("Cable hole 7", "back wall (+Y)", "11 mm from cable hole 6", "drilled by hand, O3.8"),
         ("S1 toggle", "right wall (+X)", f"y = {n1(B['S1_Y'])}, z = {n1(B['S1_Z'])}", "O6.4"),
         ("Status LED", "front wall (-Y)", f"x = {n1(B['LED_X'])}, z = {n1(B['LED_Z'])}", "O4.0 (drill 4.6)"),
         ("Vent hood + drain", "right wall (+X)", f"y = {n1(B['VENT_Y'])}", "printed, opens downward"),
         ("Veroboard centre", "floor", f"x = {n1(B['vero_c'][0])}, y = {n1(B['vero_c'][1])}", "4 x M3"),
         ("Relay board centre", "floor", f"x = {n1(B['relay_c'][0])}, y = {n1(B['relay_c'][1])}", "4 standoffs, 6 high")]

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 18mm }
@page sheet { size: 297mm 210mm; margin: 0 }
*{box-sizing:border-box} body{font:10.5pt/1.45 'Liberation Sans',Arial,sans-serif;color:#111;margin:0}
h1{font-size:18pt;margin:0 0 5mm;border-bottom:1.2pt solid #111;padding-bottom:2mm;break-before:page}
h2{font-size:12.5pt;margin:6mm 0 2mm;break-after:avoid} table{border-collapse:collapse;width:100%;margin:2mm 0 5mm;font-size:8.5pt} tr{break-inside:avoid}
caption{caption-side:top;text-align:left;font-weight:bold;padding-bottom:1mm;font-size:9pt} th,td{border:0.5pt solid #555;padding:1.2mm 1.8mm;vertical-align:top;text-align:left} th{background:#e6e6e6}
.sheet{page:sheet;break-before:page;break-after:page;width:297mm;height:210mm;overflow:hidden} .sheet img{display:block;width:297mm;height:210mm}
.title{padding-top:25mm} .title h1{border:0;font-size:30pt;line-height:1.15;margin-bottom:4mm;break-before:auto} .title .sub{font-size:13pt;margin-bottom:8mm} .title img{display:block;width:100%;max-height:150mm;object-fit:contain}
.abstract{border-left:3pt solid #111;padding:1mm 0 1mm 5mm;margin:4mm 0 8mm;font-size:11.5pt}
ul.toc{list-style:none;padding-left:0;columns:2;font-size:9.5pt} ul.toc li{padding:0.3mm 0;break-inside:avoid}
"""

def build():
    H = []
    H.append('<section class="title"><h1>Wireless LED light bar controller</h1><div class="sub">ESP32-C3 box, Android app and a printed PETG enclosure.<br>Electrical, mechanical and software documentation.</div>'
             '<img src="../images/box.png" alt="CAD render of the box"><p>github.com/Bobike123 &middot; December 2026</p></section>')
    H.append('<h1>Abstract</h1><div class="abstract">I built a wireless controller for my LED light bar because I felt like it.<br><br>'
             'My car has an off-road light bar with four functions: a low-power road-legal beam, a full-power boost beam, and a white or amber position light. '
             'Instead of running switches and wires into the cabin, I put a small box in the engine bay and switch it from my phone. The box is an ESP32-C3 with a relay board, '
             'it has its own Android app, and I designed and printed the case myself. High beam still decides when the main light is on; the box only decides whether it is allowed to and in which mode.</div>'
             '<h2>How you use it</h2><p>Open the app, hold to connect, and you get two switches: <b>Power</b> and <b>Off-road</b>.</p>'
             + table("1", "What the switches do", ["Power", "Off-road", "Position light", "High beam gives"],
                     [("off", "-", "off", "nothing from the bar"), ("on", "off", "white", "Legal beam"), ("on", "on", "amber", "Boost beam")])
             + table("2", "Specifications", ["Item", "Value"],
                     [("Supply", "12 V from the car: ignition feed for the box, battery for the bar"), ("Controller", "ESP32-C3 SuperMini"),
                      ("Links", "Bluetooth LE (main), Wi-Fi access point (optional)"), ("App", "Android 8 or newer, written in Java"),
                      ("Box", f"{n1(B['OX'])} x {n1(B['OY'])} x {n1(B['TOP'] + B['LID_T'])} mm, 3D printed PETG"),
                      ("Protection", "4 fuses, relays that rest open, watchdog, 4-digit code with lockout")]))
    H.append("@@TOC@@")
    H.append('<h1>1 Electrical</h1><p>Two car relays do the heavy lifting, and both sit screwed on the box lid. <b>Relay 1</b> switches the bar on: its coil is fed by the high beam, '
             'but the wire goes through channel 1 of the box first. <b>Relay 2</b> picks the mode: at rest the current goes to the Legal wire, and when the amber wire is live it flips to Boost. '
             'So the ESP32 never sees the high beam signal or any of the bar current. It only closes small relays.</p>' + sheets("BOX-E-01"))
    H.append("<h1>1.1 Wiring in the car</h1>" + table("3", "Fuses", ["Fuse", "Rating", "Where", "Protects", "Wire"], fuses)
             + table("4", "Cables", ["#", "From", "To", "Colour", "mm2"], cables)
             + "<p>No ground goes to the car body: cables 8, 11 and 13 all return to battery negative through black wire.</p>"
             + table("5", "Protection and fail-safe", ["Measure", "What it does"], protect)
             + "<p>If the box ever dies: disconnect the battery, take cables 9 and 12 out of the box, join and tape them. High beam then lights the bar in Legal, like a normal light bar.</p>"
             + sheets("BOX-E-03"))
    H.append("<h1>1.2 Inside the box</h1>" + table("6", "Parts", ["Ref", "Part", "Job"], parts)
             + table("7", "Netlist (printed veroboard hole names). A script checks that every net is connected and none are shorted", ["Net", "Points"], nets)
             + table("8", "Veroboard build data", ["Item", "Holes"], other)
             + "<p>Build rule: every part leg and wire goes in from the plain side, and you only solder on the copper side. The relay board jumpers sit on Com + High on all four channels.</p>"
             + sheets("BOX-E-02", "BOX-E-04", "BOX-E-05", "BOX-E-06", "BOX-E-07"))
    H.append("<h1>1.3 Internal wire list</h1><p>Lengths follow the routes on BOX-E-07; the cut length includes 35 mm of slack. Wide wire is 2 mm copper, the rest is jumper wire.</p>"
             + table("9", "Wires (mm)", ["Wire", "From", "To", "Cable", "Colour", "Type", "Route", "Cut"],
                     [(w["id"], w["a"], w["b"], w["cable"] or "-", w["colour"], w["kind"], w["route"], w["cut"]) for w in wires]))
    H.append('<h1>2 Mechanical</h1><p>A two-part printed box: a base that holds the relay board and the veroboard, and a lid that fits over it like a cap. The two car relays are screwed on top of the lid. '
             'I modelled it as Python code (cad/box.py), so every size in the drawings comes straight from the model, and the script checks itself for things like parts colliding with plastic.</p>'
             '<h2>Design choices</h2><ul><li><b>Lid screws go in sideways</b>, into nyloc nuts held in the walls, so nothing pokes through the top where the relays sit.</li>'
             '<li><b>Vent hood that opens downward</b> with a drain under it: the box can breathe and water cannot run in.</li>'
             '<li><b>Built for vibration:</b> wall ribs, filleted posts, zip-tie lugs for the lid and four tie-down tabs.</li>'
             '<li><b>Ribs under the lid</b> hold the relay board down. There is also a car silhouette in relief, because why not.</li></ul>'
             + table("10", "Materials and hardware", ["Material / part", "Used for", "Why / note"], materials)
             + '<h2>Printing</h2><p>Base floor down, lid top face down. Recommended settings: 0.2 mm layers, 9 perimeters, 40 % gyroid infill (100 % on tabs and pads), PETG at 240-250 C.</p>')
    H.append("<h1>2.1 Dimensions</h1>" + table("11", "Main dimensions (mm)", ["Quantity", "Value"], dims)
             + table("12", "Feature positions (mm, from the box centre; z from the underside)", ["Feature", "Where", "Position", "Size / note"], feat)
             + "<p>Height stack from the floor: 6 standoff + 17.5 relay board + 2.5 air + 4.5 lid rib = 30.5. The relay board and the step-down module were measured with a caliper; "
             "relay board terminal positions are estimates from photos (about 2 mm). Cable hole 7 was drilled by hand and is not in the CAD model.</p>"
             + sheets("BOX-M-01", "BOX-M-02", "BOX-M-03", "BOX-M-04", "BOX-M-05", "BOX-M-06", "BOX-M-07"))
    H.append('<h1>3 Software</h1><p>Three parts: the firmware on the ESP32 (C++, Arduino), the Android app (plain Java, built with a shell script, no Gradle) and tests that run on a laptop.</p>'
             '<h2>Firmware</h2><ul><li>All switching rules are in one small file, logic.h, with no hardware calls in it, so it can be tested on a computer.</li>'
             '<li>Turning things <b>on</b> needs the current boot ID and counter, so an old or repeated message cannot do it. <b>Power off</b> is always accepted.</li>'
             '<li>The bar stays amber until its position power is cut, so going back to white the box drops that power for 1.5 s on purpose.</li>'
             '<li>Watchdog of 5 s; after a crash or brownout everything starts off.</li>'
             '<li>Updates over Wi-Fi with a password (ota.sh), so the box does not have to be opened.</li></ul>'
             '<h2>Security</h2><ul><li>Bluetooth is encrypted, and a phone can do nothing before it sends the 4-digit code. 5 wrong tries lock it for 60 s.</li>'
             '<li>The first phone in is the owner. It can change the code, block or remove phones, close the list to new ones, and set what happens at power-on.</li>'
             '<li>Wi-Fi is off unless chosen, protected by a WPA2 password, and can only switch.</li>'
             '<li>No passwords in the repository: they live in secrets.h, with secrets.example.h as the template.</li></ul>'
             '<h2>Tests</h2>' + table("13", "Automated tests", ["Test", "Checks"],
                     [("check/gate_test.cpp", "code, lockout, phone list, blocking"), ("check/check.cpp", "switching rules with a long random run, and the web server"),
                      ("check/page.mjs", "the switch page in headless Chrome: touch, keyboard, two phones, lost connection"), ("app/check.mjs", "the Bluetooth bridge in the app"),
                      ("check/ble_test.py", "against a real chip, over Bluetooth")])
             + sheets("BOX-S-01", "BOX-S-02", "BOX-S-03", "BOX-S-04", "BOX-S-05", "BOX-S-06", "BOX-S-07"))
    H.append('<h1>4 Where it stands</h1><p>Being honest about what has been tried and what has not:</p>'
             + table("14", "Status, December 2026", ["Item", "Status"],
                     [("Box, base and lid", "printed"), ("Relays switching from the phone in the car", "seen working with an earlier software version, including Off-road"),
                      ("Laptop tests (gate, rules, web page, app bridge)", "pass"), ("Firmware version documented here", "builds; still to be flashed into the box, then the high-beam relay wire moves to GPIO3"),
                      ("1.5 s amber reset", "not yet confirmed in the car"), ("Current draw, long Boost run", "not measured"),
                      ("Water spray and engine-bay heat", "not tested; the box has no IP rating")]))
    body = "".join(H)
    toc = ('<h1>Contents</h1><ul>' + "".join(f"<li><b>{h}</b></li>" for h in ("1 Electrical", "2 Mechanical", "3 Software", "4 Where it stands")) + "</ul>"
           + "<h2>Drawings</h2><ul class='toc'>" + "".join(f"<li>{t}  {E(c)}</li>" for t, c in figs) + "</ul>")
    body = body.replace("@@TOC@@", toc)
    html = f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Wireless LED light bar controller</title><style>{CSS}</style></head><body>{body}</body></html>'
    (ROOT / "Box-Report.html").write_text(html)
    print("wrote Box-Report.html", len(html))

if __name__ == "__main__":
    build()
    if "--pdf" in sys.argv:
        subprocess.run(["google-chrome-stable", "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={ROOT/'Box-Report.pdf'}", (ROOT / "Box-Report.html").as_uri()], check=True)
        print("wrote Box-Report.pdf")
