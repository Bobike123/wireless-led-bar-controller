"""Orthographic views and sections of the box solids, exact from the CAD (manifold3d), with hidden-line removal by z-buffer.
A view is defined by two unit vectors (right, up) in model coordinates; the viewer sits on the +n side, n = right x up.
Sections: the solid is cut by the plane at depth d0 and the part in front of it is removed; cut faces are hatched (ISO 128-50).
Used by draw_mech.py; sheet.py supplies the line widths."""
import math
import numpy as np, trimesh
from shapely.geometry import Polygon, LineString
from sheet import THICK, THIN, f

PX = 8.0           # z-buffer pixels per mm
TOL = 0.30         # mm: an edge sample is hidden if a surface lies this much in front of it
SAMPLE = 0.25      # mm between visibility samples along an edge
ANGLE = math.radians(22)   # crease angle that counts as a drawn edge

class V:
    """Standard view vectors: (right, up)."""
    plan   = ((1, 0, 0), (0, 1, 0))     # from above
    bottom = ((1, 0, 0), (0, -1, 0))
    front  = ((1, 0, 0), (0, 0, 1))     # from -y
    rear   = ((-1, 0, 0), (0, 0, 1))    # from +y
    right  = ((0, 1, 0), (0, 0, 1))     # from +x
    left   = ((0, -1, 0), (0, 0, 1))    # from -x

def to_view(man, right, up):
    right, up = np.array(right, float), np.array(up, float)
    n = np.cross(right, up)
    return man.transform(np.c_[np.array([right, up, n]), np.zeros(3)].tolist())

def depth_axis(view):
    return np.cross(np.array(view[0], float), np.array(view[1], float))

def rings_to_poly(rings):
    """Even-odd union of closed rings (outer contours and holes) -> shapely geometry."""
    polys = sorted((Polygon(r) for r in rings if len(r) >= 3), key=lambda p: -abs(p.area))
    g = None
    for p in polys:
        p = p if p.is_valid else p.buffer(0)
        g = p if g is None else g.symmetric_difference(p)
    return g

def mesh_of(m):
    g = m.to_mesh()
    return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3].astype(float), np.asarray(g.tri_verts), process=True)

def zbuffer(tris, bounds, px=PX):
    (u0, v0, u1, v1) = bounds
    Wp, Hp = int((u1 - u0)*px) + 6, int((v1 - v0)*px) + 6
    zb = np.full((Hp, Wp), -1e9)
    for t in tris:
        x = (t[:, 0] - u0)*px + 3; y = (v1 - t[:, 1])*px + 3
        xa, xb = max(int(math.floor(x.min())), 0), min(int(math.ceil(x.max())) + 1, Wp)
        ya, yb = max(int(math.floor(y.min())), 0), min(int(math.ceil(y.max())) + 1, Hp)
        den = (y[1]-y[2])*(x[0]-x[2]) + (x[2]-x[1])*(y[0]-y[2])
        if abs(den) < 1e-12 or xb <= xa or yb <= ya:
            continue
        gx, gy = np.meshgrid(np.arange(xa, xb) + 0.5, np.arange(ya, yb) + 0.5)
        l0 = ((y[1]-y[2])*(gx-x[2]) + (x[2]-x[1])*(gy-y[2]))/den
        l1 = ((y[2]-y[0])*(gx-x[2]) + (x[0]-x[2])*(gy-y[2]))/den
        l2 = 1 - l0 - l1
        z = l0*t[0, 2] + l1*t[1, 2] + l2*t[2, 2]
        hit = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6) & (z > zb[ya:yb, xa:xb])
        zb[ya:yb, xa:xb][hit] = z[hit]
    return zb

def neighbourhood_min(zb):
    p = np.pad(zb, 1, mode="edge")
    return np.minimum.reduce([p[i:i + zb.shape[0], j:j + zb.shape[1]] for i in range(3) for j in range(3)])

class View:
    """Result: .lines = list of (2,2) arrays of visible edge segments (view coords); .cuts = [(key, shapely geometry)]."""
    def __init__(self):
        self.lines, self.cuts, self.bounds = [], [], None

def render(parts, view, cut=None, mask=(), px=PX):
    """parts: [(key, Manifold)] in model coords. view: (right, up). cut: depth d0 along n; the part with depth > d0 is removed.
    mask: [(u0, v0, u1, v1)] regions where edges are dropped (engravings, pixel relief). Returns View."""
    out = View()
    vm = []
    for key, m in parts:
        mv = to_view(m, *view)
        if cut is not None:
            full = mv
            mv = mv.trim_by_plane((0, 0, -1), -cut)
            out.cuts.append((key, rings_to_poly([np.asarray(p) for p in full.slice(cut).to_polygons()])))
        if not mv.is_empty():
            vm.append((key, mv))
    allv = np.vstack([np.asarray(m.to_mesh().vert_properties)[:, :3] for _, m in vm])
    out.bounds = (allv[:, 0].min(), allv[:, 1].min(), allv[:, 0].max(), allv[:, 1].max())
    meshes = [(k, mesh_of(m)) for k, m in vm]
    tris = np.vstack([t.triangles[t.face_normals[:, 2] > 1e-6] for _, t in meshes])
    zb = zbuffer(tris, out.bounds, px)
    zn = neighbourhood_min(zb)
    u0, v0, u1, v1 = out.bounds
    for key, t in meshes:
        adj, ae, ang = t.face_adjacency, t.face_adjacency_edges, t.face_adjacency_angles
        front = t.face_normals[:, 2] > 1e-6
        sel = ((ang > ANGLE) | (front[adj[:, 0]] != front[adj[:, 1]])) & (front[adj[:, 0]] | front[adj[:, 1]])
        e = t.vertices[ae[sel]]                                    # (E, 2, 3)
        for (a, b, c, d) in mask:                                  # drop masked regions (padded 0.1: pixel edges lie exactly on the box)
            a, b, c, d = a - 0.1, b - 0.1, c + 0.1, d + 0.1
            ins = lambda p: (p[:, 0] > a) & (p[:, 0] < c) & (p[:, 1] > b) & (p[:, 1] < d)
            e = e[~(ins(e[:, 0]) & ins(e[:, 1]))]
        if len(e) == 0:
            continue
        ln = np.linalg.norm(e[:, 1, :2] - e[:, 0, :2], axis=1)
        n = np.maximum(np.ceil(ln/SAMPLE).astype(int), 1) + 1
        for i in range(len(e)):
            ts = np.linspace(0, 1, n[i])[:, None]
            p = e[i, 0] + (e[i, 1] - e[i, 0])*ts
            ix = np.clip(((p[:, 0] - u0)*px + 3).astype(int), 0, zb.shape[1] - 1)
            iy = np.clip(((v1 - p[:, 1])*px + 3).astype(int), 0, zb.shape[0] - 1)
            vis = zn[iy, ix] <= p[:, 2] + TOL
            if not vis.any():
                continue
            if vis.all():
                out.lines.append(p[[0, -1], :2]); continue
            idx = np.flatnonzero(np.diff(np.r_[0, vis.astype(int), 0]))
            for s, t_ in zip(idx[::2], idx[1::2]):
                if t_ - s >= 2:
                    out.lines.append(p[s:t_, :2][[0, -1]])
    return out

def hatch(geom, spacing, angle=45.0):
    """Hatch segments (u, v) inside a shapely geometry at the given spacing (model mm) and angle (deg)."""
    if geom is None or geom.is_empty:
        return []
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    x0, y0, x1, y1 = geom.bounds
    cx, cy = (x0 + x1)/2, (y0 + y1)/2
    R = math.hypot(x1 - x0, y1 - y0)/2 + 1
    segs = []
    k = -int(R/spacing) - 1
    while k*spacing < R + spacing:
        c = k*spacing
        a = (cx + ca*(-R) - sa*c, cy + sa*(-R) + ca*c)
        b = (cx + ca*R - sa*c, cy + sa*R + ca*c)
        inter = geom.intersection(LineString([a, b]))
        for g in (inter.geoms if hasattr(inter, "geoms") else [inter]):
            if g.geom_type == "LineString" and g.length > 0.05:
                segs.append(np.array(g.coords))
        k += 1
    return segs

def draw_view(sh, v, ox, oy, s, hatch_pitch=2.0, hatch_angle=None, cut_w=THICK*1.35):
    """Draw a View on a Sheet. Model (u, v) -> sheet (ox + s*u, oy - s*v)."""
    P = lambda a: [(ox + s*x, oy - s*y) for x, y in a]
    d = []
    for ln in v.lines:
        (x0, y0), (x1, y1) = P(ln)[0], P(ln)[-1]
        d.append(f"M{f(x0)} {f(y0)}L{f(x1)} {f(y1)}")
    if d:
        sh.path("".join(d), THICK, join="round")
    for i, (key, g) in enumerate(v.cuts):
        if g is None or g.is_empty:
            continue
        ang = hatch_angle if hatch_angle is not None else (45 if i % 2 == 0 else 135)
        hd = []
        for sg in hatch(g, hatch_pitch/s, ang):
            q = P(sg)
            hd.append("M" + "L".join(f"{f(x)} {f(y)}" for x, y in q))
        if hd:
            sh.path("".join(hd), 0.14)
        geoms = g.geoms if hasattr(g, "geoms") else [g]
        for pg in geoms:
            if pg.geom_type != "Polygon":
                continue
            for ring in [pg.exterior, *pg.interiors]:
                sh.poly(P(list(ring.coords)), cut_w)
