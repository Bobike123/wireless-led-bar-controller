# Report

`Box-Report.pdf` (and `.html`): 1 Electrical, 2 Mechanical, 3 Software.
Drawings are in `drawings/` (BOX-E-01..07 electrical, BOX-M-01..07 mechanical, BOX-S-01..07 software), one A4 landscape sheet each.

Rebuild from `build/` (needs numpy, trimesh, shapely, pillow, mapbox-earcut, manifold3d 3.5 (4 does not work) and Google Chrome):

    python draw_mech.py            # M-01..M-07
    python draw_elec_a.py          # E-04, E-05, E-07 (+ wires.json)
    python draw_elec_b.py          # E-01, E-02
    python draw_elec_c.py          # E-03, E-06
    python draw_soft.py            # S-01..S-07 (no CAD needed)
    python build_report.py --pdf   # HTML + PDF

`model.py` reads `cad/box.py` and `cad/wiring.py` without writing any CAD file.
