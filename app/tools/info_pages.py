#!/usr/bin/env python3
"""Fills the app's assets folder (argv[1]) with the offline Info pages: the drawing sheets in report/drawings, plus
pages/layout.html (3-D box) and pages/wiring-2d.html (car wiring) stripped to their drawings. Called by app/build.sh.
The two pages are local working documents, not in git: without them the app is built without those three Info rows."""
import re, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent
ROOT = APP.parent
out = Path(sys.argv[1]) / "info"
(out / "drawings").mkdir(parents=True)

def offline(text):
    text = re.sub(r'<link\b[^>]*fonts\.(?:googleapis|gstatic)[^>]*>', '', text)
    text = text.replace("https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js", "three.min.js")
    text = re.sub(r'https://claude\.ai/artifact/WNAqPVRW7ncQCKsNyfPFBx', 'wiring-2d.html', text)
    text = re.sub(r'<a href="https://[^"]*"', '<a', text)          # other web links cannot open offline
    if '<meta name="viewport"' not in text:
        text = text.replace('<head>', '<head><meta name="viewport" content="width=device-width,initial-scale=1">', 1)
    left = re.findall(r'(?:src|href)="(https?://[^"]*)"', text)
    if left:
        sys.exit(f"still needs the internet: {left}")
    return text

def strip(src, css, name):
    """A copy of one of the project's pages showing only the parts the css leaves visible (the scripts still run)."""
    if not (APP / "pages" / src).exists():
        return
    text = offline((APP / "pages" / src).read_text())
    assert "</head>" in text, src
    back = ('<button aria-label="Back" onclick="history.back()" style="position:fixed;left:12px;bottom:16px;z-index:99;width:48px;height:48px;'
            'border:0;border-radius:24px;background:#14161c;color:#fff;font-size:26px;box-shadow:0 2px 8px #0006">&#8249;</button>')
    text = text.replace("</head>", f"<style>{css}</style></head>", 1)
    (out / name).write_text(text.replace("</body>", back + "</body>", 1) if "</body>" in text else text + back)

HIDE = "{display:none!important}"
# wiring-2d.html: .scroll boxes are the map, the wire table and the relay socket colour form
WIRING = "main>:not(.scroll),.scroll:has(input)" + HIDE + "body{margin:0}main{padding:8px;max-width:none}#map{width:100%!important;min-width:0!important;height:auto}"
strip("wiring-2d.html", WIRING + ".scroll:has(#wires)" + HIDE, "system.html")
strip("wiring-2d.html", WIRING + ".scroll:has(#map)" + HIDE, "wires.html")
# layout.html: only the 3-D view of the flat box (and the bare board); no stacked box, no text
strip("layout.html", "body>header,nav,section:not(#box),footer,#views,#viewcar,#rq,#stackpanel,#cables,#status,#ctl,#info,#boxparts,"
      "button[data-lay=stack],#box p,#box .mut" + HIDE, "box3d.html")

# every drawing sheet, one page per discipline; the title is read from the sheet's title block
registry = dict(re.findall(r'\("(BOX-[EMS]-\d\d)", "([^"]+)"', (ROOT / "report/build/build_report.py").read_text()))
sheets = {}
for svg in sorted((ROOT / "report/drawings").glob("BOX-*.svg")):
    shutil.copy(svg, out / "drawings" / svg.name)
    sheets.setdefault(svg.stem.split("-")[1], []).append(svg.stem)

# Info pages' look. Amber is the icon's. --top keeps the tabs reachable while the list scrolls.
CSS = """<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{color-scheme:dark;--card:#14161c;--line:#272b35;--mute:#9aa1ad;--amber:#ffb000}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{max-width:1100px;margin:0 auto;padding:4px 16px 48px;background:#000;color:#fff;font:16px/1.4 system-ui,sans-serif}
h1{font-size:28px;letter-spacing:-.02em;margin:8px 0 16px}
a{color:inherit;text-decoration:none}
a:active,button:active{opacity:.65}
.row{display:flex;align-items:center;gap:12px;min-height:72px;padding:14px 16px;border:1px solid var(--line);border-radius:16px;background:var(--card)}
.row b{display:block;font-size:17px}.row small{display:block;color:var(--mute);font-size:14px}
.row::after{content:"›";margin-left:auto;color:var(--amber);font-size:28px;line-height:1}
.hero{border-color:#5a4410;background:linear-gradient(135deg,#2a2008,var(--card) 65%)}
nav{position:sticky;top:0;z-index:1;padding:12px 0;background:#000}
nav div{display:flex;gap:4px;padding:4px;border:1px solid var(--line);border-radius:999px;background:var(--card)}
nav button{flex:1;min-width:0;min-height:48px;padding:0 4px;border:0;border-radius:999px;background:none;color:var(--mute);font:600 15px system-ui,sans-serif}
nav button[aria-selected=true]{background:var(--amber);color:#000}
section{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px}
section[hidden]{display:none}
section .row{grid-column:1/-1}
.sheet{display:block;border:1px solid var(--line);border-radius:16px;background:var(--card);overflow:hidden}
.sheet img{display:block;width:100%;aspect-ratio:297/210;background:#fff}
.sheet span{display:block;padding:8px 10px 10px;font-size:14px;line-height:1.3}
.sheet small{display:block;margin-top:2px;color:var(--mute);font-size:12px}
header{display:flex;align-items:center;gap:12px;margin:4px 0 16px}
header button{flex:none;width:48px;height:48px;border:1px solid var(--line);border-radius:24px;background:var(--card);color:#fff;font-size:26px}
header b{display:block;font-size:17px;line-height:1.3}header small{display:block;color:var(--mute);font-size:13px}
figure{margin:0 -16px}figure img{display:block;width:100%;background:#fff}
p.hint{color:var(--mute);font-size:14px;text-align:center}
</style>"""

def page(name, body):
    (out / name).write_text(f"<!doctype html><html lang=en><head>{CSS}</head><body>{body}</body></html>")

def row(href, title, sub, cls=""):
    if not (out / href).exists():   # its source page is not there (see the top of this file)
        return ""
    return f'<a class="row {cls}" href="{href}"><span><b>{title}</b><small>{sub}</small></span></a>'

def sheet_cards(key):
    """Preview cards for one discipline's sheets; each opens its own full-width page."""
    html = ""
    for c in sheets.get(key, []):
        title = registry.get(c, c)
        page(f"{c}.html", f'<header><button aria-label="Back" onclick="history.back()">&#8249;</button><div><b>{title}</b><small>{c}</small></div></header>'
             f'<figure><img src="drawings/{c}.svg" alt="{title}"></figure><p class="hint">Pinch to zoom, or turn the phone.</p>')
        html += (f'<a class="sheet" href="{c}.html"><img src="drawings/{c}.svg" alt="" loading="lazy">'
                 f'<span>{title}<small>{c}</small></span></a>')
    return html

# id, tab label, the rows above that discipline's sheets
TABS = (("e", "Electrical", row("wires.html", "Wire list", "From, to, size, length")),
        ("m", "Mechanical", row("box3d.html", "The box in 3-D", "One finger moves, two turn and zoom")),
        ("s", "Software", ""))
tabs = "".join(f'<button role="tab" id="t-{k}" aria-controls="{k}" aria-selected="false">{label}</button>' for k, label, _ in TABS)
panels = "".join(f'<section role="tabpanel" id="{k}" aria-labelledby="t-{k}" hidden>{rows}{sheet_cards(k.upper())}</section>' for k, _, rows in TABS)
page("index.html", "<h1>Led bar Bluetooth</h1>" + row("system.html", "Whole system in the car", "Battery, fuses, relays, box, bar", "hero")
     + f'<nav><div role="tablist">{tabs}</div></nav>{panels}'
     # the open tab lives in the address (#tab-x, never a section id: that would scroll), so Back returns to it
     + """<script>
const tabs=[...document.querySelectorAll('[role=tab]')];
function show(k){for(const t of tabs){const on=t.id==='t-'+k;t.setAttribute('aria-selected',on);document.getElementById(t.id.slice(2)).hidden=!on;}
  history.replaceState(null,'','#tab-'+k);}
for(const t of tabs)t.onclick=()=>{show(t.id.slice(2));const n=document.querySelector('nav');if(scrollY>n.offsetTop)scrollTo(0,n.offsetTop);};
const k0=location.hash.slice(5);show(['e','m','s'].includes(k0)?k0:'e');
</script>""")
# comic ink and softer white, like the app (src/ledbar/bt/Look.java); the drawing sheets are dimmed, not recoloured
SOFT = ("<style>body{color:#cbced6}*{border-radius:6px!important}header button{color:#cbced6}.row,.sheet{border:2px solid #cbced6!important;box-shadow:4px 4px 0 #5c4300}"
        ".sheet img,figure img{filter:brightness(.84)}</style></head>")
for f in out.rglob("*.html"):
    f.write_text(f.read_text().replace("</head>", SOFT, 1))
print("info pages:", {k: len(v) for k, v in sheets.items()})
