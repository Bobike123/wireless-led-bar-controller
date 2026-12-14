"""ISO-style A4 landscape drawing sheet in SVG (mm units).
ISO 5457 sheet (20 mm filing margin, 10 mm others), ISO 7200 title block, ISO 128 line types (group 0.35/0.18),
ISO 129-1 dimensioning (closed filled arrows, extension lines with gap, aligned text), ISO 5456-2 projection symbol."""
import math
from xml.sax.saxutils import escape

FONT = "Liberation Sans, Arial, sans-serif"
W, H = 297.0, 210.0
FX0, FY0, FX1, FY1 = 20.0, 10.0, 287.0, 200.0        # drawing frame
TBX, TBY, TBW, TBH = 107.0, 168.0, 180.0, 32.0       # title block
THICK, THIN = 0.35, 0.18
INK, GREY = "#000", "#666"

def f(v):
    return f"{v:.3f}".rstrip("0").rstrip(".")

def num(v):
    """Dimension text: 1 decimal, none if whole."""
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s

class Sheet:
    def __init__(self, number, title, scale="1:1", rev="1", sheet=(1, 1), projection="first", notes=None, status="", date="2026-12-14", dims=True):
        self.dims = dims   # False on schematics and software sheets: no dimension/CAD note
        self.o = []
        self.number, self.title, self.scale, self.rev, self.sheet = number, title, scale, rev, sheet
        self.projection, self.notes, self.status, self.date = projection, notes or [], status, date

    # ---------- primitives (sheet mm) ----------
    def add(self, s):
        self.o.append(s)

    def line(self, x0, y0, x1, y1, w=THIN, dash=None, color=INK, cap="butt"):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{f(x0)}" y1="{f(y0)}" x2="{f(x1)}" y2="{f(y1)}" stroke="{color}" stroke-width="{w}"{d} stroke-linecap="{cap}"/>')

    def path(self, d, w=THIN, fill="none", dash=None, color=INK, join="round"):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{w}"{da} stroke-linejoin="{join}" stroke-linecap="round"/>')

    def poly(self, pts, w=THICK, close=True, fill="none", dash=None, color=INK):
        d = "M" + "L".join(f"{f(x)} {f(y)}" for x, y in pts) + ("Z" if close else "")
        self.path(d, w, fill, dash, color)

    def rect(self, x, y, w, h, lw=THICK, fill="none", dash=None, color=INK):
        self.add(f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" fill="{fill}" stroke="{color}" stroke-width="{lw}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def circle(self, x, y, r, w=THICK, fill="none", dash=None, color=INK):
        self.add(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{fill}" stroke="{color}" stroke-width="{w}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def text(self, x, y, s, size=3.0, anchor="start", weight="normal", rot=0, color=INK, italic=False, base="auto"):
        t = f' transform="rotate({f(rot)} {f(x)} {f(y)})"' if rot else ""
        st = ' font-style="italic"' if italic else ""
        self.add(f'<text x="{f(x)}" y="{f(y)}" font-family="{FONT}" font-size="{f(size)}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}" dominant-baseline="{base}"{st}{t}>{escape(str(s))}</text>')

    def arrow(self, x, y, ang, size=2.6):
        """Closed filled arrow (ISO 129-1), tip at (x, y), pointing along angle ang (radians)."""
        a = math.radians(10)
        p1 = (x - size*math.cos(ang - a), y - size*math.sin(ang - a))
        p2 = (x - size*math.cos(ang + a), y - size*math.sin(ang + a))
        self.add(f'<path d="M{f(x)} {f(y)}L{f(p1[0])} {f(p1[1])}L{f(p2[0])} {f(p2[1])}Z" fill="{INK}" stroke="none"/>')

    # ---------- dimensions (sheet mm, caller converts model -> sheet) ----------
    def dim(self, p, q, off, text, side=1, ext_extra=1.2, size=2.8, inside=None, tol=None):
        """Aligned linear dimension between sheet points p and q; dimension line `off` mm to the side (left of p->q if side=1).
        Text above the line, unidirectional reading from the bottom/right (ISO 129-1 method 1: aligned)."""
        (x0, y0), (x1, y1) = p, q
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-6:
            return
        ux, uy = (x1 - x0)/L, (y1 - y0)/L
        nx, ny = -uy*side, ux*side                       # unit normal toward the dimension line
        a = (x0 + nx*off, y0 + ny*off)
        b = (x1 + nx*off, y1 + ny*off)
        sg = 1 if off >= 0 else -1
        for (px, py), (ex, ey) in ((p, a), (q, b)):     # extension lines: 0.8 gap from the feature, 1.2 past the dimension line
            gx, gy = nx*sg*0.8, ny*sg*0.8
            self.line(px + gx, py + gy, ex + nx*sg*ext_extra, ey + ny*sg*ext_extra, THIN)
        self.line(*a, *b, THIN)
        ang = math.atan2(uy, ux)
        tw = len(text)*size*0.55 + 1.2
        fits = L > tw + 5.5 if inside is None else inside
        if fits:
            self.arrow(*a, ang + math.pi); self.arrow(*b, ang)
        else:                                            # arrows outside, pointing in
            self.arrow(*a, ang); self.arrow(*b, ang + math.pi)
            self.line(a[0] - ux*5, a[1] - uy*5, a[0], a[1], THIN); self.line(b[0], b[1], b[0] + ux*5, b[1] + uy*5, THIN)
        mx, my = (a[0] + b[0])/2, (a[1] + b[1])/2
        rot = math.degrees(ang)
        if rot > 90.001 or rot <= -90.001:               # keep text readable from the bottom or the right
            rot += 180
        tx, ty = mx - (nx*sg)*0.9 * (1 if abs(rot - math.degrees(ang)) < 1 else -1) * 0, my
        # text sits 0.9 mm above the line, on the side away from the part when offset > 0
        r = math.radians(rot)
        tx, ty = mx + math.sin(r)*0.9, my - math.cos(r)*0.9
        if not fits:                                     # long text outside: shift to the right of the arrows
            tx += math.cos(r)*(L/2 + 3 + tw/2); ty += math.sin(r)*(L/2 + 3 + tw/2)
        self.text(tx, ty, text + (f" {tol}" if tol else ""), size, "middle", rot=rot, base="auto")

    def leader(self, tip, text, to, size=2.8, anchor=None, dot=False):
        """Leader line from the feature (tip) to a text anchor point `to`; arrow at the feature (or a dot inside the part)."""
        (x, y), (tx, ty) = tip, to
        ang = math.atan2(y - ty, x - tx)
        self.line(tx, ty, x, y, THIN)
        if dot:
            self.circle(x, y, 0.45, 0.1, INK, color=INK)
        else:
            self.arrow(x, y, ang)
        if anchor is None:
            anchor = "start" if tx >= x else "end"
        lines = text if isinstance(text, (list, tuple)) else [text]
        for i, s in enumerate(lines):
            self.text(tx + (0.8 if anchor == "start" else -0.8), ty + 1.0 + i*size*1.25 - (size*1.25 if len(lines) > 1 and False else 0), s, size, anchor, base="auto")

    def centre(self, x0, y0, x1, y1):
        self.line(x0, y0, x1, y1, THIN, dash="6 1.2 1 1.2")

    def hidden(self, x0, y0, x1, y1):
        self.line(x0, y0, x1, y1, THIN, dash="2.2 1")

    # ---------- frame, title block ----------
    def projection_symbol(self, cx, cy, first=True, s=1.0):
        """ISO 5456-2 symbol: frustum (side view) and two concentric circles (end view). First angle: frustum left, circles right."""
        h = 6.0*s
        fr = [(0, -h/2*0.75), (9*s, -h/2), (9*s, h/2), (0, h/2*0.75)]
        circ = (14*s + 4.0*s, 0)
        parts = []
        def T(x, y, flip):
            return (cx + (-(x - 13*s) if flip else (x - 13*s)), cy + y)
        flip = not first
        self.poly([T(x, y, flip) for x, y in fr], THIN)
        self.line(*T(0, -h/2*0.75, flip), *T(0, h/2*0.75, flip), THIN)
        cxx, cyy = T(circ[0], 0, flip)
        self.circle(cxx, cyy, h/2, THIN); self.circle(cxx, cyy, h/2*0.75, THIN)
        self.centre(*T(-1, 0, flip), *T(9*s + 1, 0, flip))
        self.centre(cxx - h/2 - 1.5, cyy, cxx + h/2 + 1.5, cyy)

    def frame(self):
        self.rect(0, 0, W, H, 0.1, color="#bbb")                  # sheet edge
        self.rect(FX0, FY0, FX1 - FX0, FY1 - FY0, THICK*1.4)
        # centring marks
        for x in (W/2,):
            self.line(x, 0, x, FY0, THICK*1.4); self.line(x, FY1, x, H, THICK*1.4)
        for y in (H/2,):
            self.line(0, y, FX0, y, THICK*1.4); self.line(FX1, y, W, y, THICK*1.4)
        x, y, w, h = TBX, TBY, TBW, TBH
        self.rect(x, y, w, h, THICK*1.4)
        # row split and cells
        self.line(x, y + 16, x + w, y + 16, THICK)
        cells1 = [(0, 112), (112, 46), (158, 22)]                 # title | drawing number | revision
        cells2 = [(0, 30), (30, 34), (64, 26), (90, 30), (120, 30), (150, 30)]
        for off, _ in cells1[1:]:
            self.line(x + off, y, x + off, y + 16, THIN)
        for off, _ in cells2[1:]:
            self.line(x + off, y + 16, x + off, y + h, THIN)
        lab = lambda cx, cy, s: self.text(cx + 1.0, cy + 2.2, s, 1.7, color=GREY)
        lab(x, y, "TITLE"); lab(x + 112, y, "DRAWING NUMBER"); lab(x + 158, y, "REV.")
        for (off, _), s in zip(cells2, ["SCALE", "PROJECTION", "UNITS", "DATE", "DRAWN BY", "SHEET"]):
            lab(x + off, y + 16, s)
        self.text(x + 1.5, y + 11.2, self.title, 4.6 if len(self.title) < 46 else 3.8, weight="bold")
        self.text(x + 113.5, y + 11.2, self.number, 4.0, weight="bold")
        self.text(x + 159.5, y + 11.2, self.rev, 4.0, weight="bold")
        self.text(x + 1.5, y + 28.2, self.scale, 4.2, weight="bold")
        self.projection_symbol(x + 30 + 17, y + 24.4, self.projection == "first", 0.78)
        self.text(x + 65, y + 27.6, "mm", 3.4)
        self.text(x + 91, y + 27.6, self.date, 3.2)
        self.text(x + 121, y + 27.6, "CAD script", 3.2)
        self.text(x + 151, y + 27.6, f"{self.sheet[0]} of {self.sheet[1]}", 3.4)
        # notes and status, left of the title block
        ny = TBY + 3.5
        self.text(FX0 + 1.5, ny, "GENERAL NOTES", 2.2, weight="bold")
        gen = ["Dimensions in mm. Nominal CAD values; FDM printing tolerance not controlled.",
               "Source: cad/box.py and cad/wiring.py; every value is read from the model."] if self.dims else []
        import textwrap
        rows = [r for n in gen + self.notes for r in textwrap.wrap(n, 64)]     # 64 chars fit the 85 mm left of the title block
        for i, r in enumerate(rows):
            self.text(FX0 + 1.5, ny + 3.6 + i*2.9, r, 2.2)
        if self.status:
            self.text(FX1 - 1.5, FY0 + 4.2, self.status, 2.6, "end", color="#a00", weight="bold")

    def svg(self):
        self.frame()
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(W)}mm" height="{f(H)}mm" viewBox="0 0 {f(W)} {f(H)}">'
                f'<rect width="{f(W)}" height="{f(H)}" fill="white"/>' + "".join(self.o) + "</svg>")
