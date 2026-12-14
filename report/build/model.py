"""Loads the box CAD (cad/box.py) without writing any file, and exposes its numbers and solids.
Source of truth for every dimension in the report: nothing is retyped. box.py is executed up to its STL export
(it runs its own assertions); wiring.py gives nets, wires and hole names. Neither writes.
"""
import re
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]            # ~/projects/ledbar
_bx = ROOT / "cad" / "box.py"
B = {"__file__": str(_bx)}
exec(compile(_bx.read_text().split("def mesh(m):")[0], str(_bx), "exec"), B)
_wr = ROOT / "cad" / "wiring.py"
W = {"__file__": str(_wr)}
exec(compile(_wr.read_text(), str(_wr), "exec"), W)

def printed(h):
    """Design hole name (CAD, docs, wiring.py) -> name printed on the veroboard: row A->X ... M->L, column n -> 57-n."""
    return chr(ord("X") - "ABCDEFGHIJKLM".index(h[0])) + str(57 - int(h[1:]))

def lid_to_print(m):
    return m

def _rect(m):
    b = m.bounding_box(); return (b[0], b[1], b[3], b[4])
# Plan-view regions (x0, y0, x1, y1) where engraving / car relief edges are left out of drawings (see sheet notes).
FLOOR_EGGS = [_rect(B["pixels"](B["text_rows"]("206<"), -12.0, 16.0, 0, 1)),
              _rect(B["pixels"](B["LIGHTBAR"], 10.0, B["vero_c"][1], 0, 1))]
LID_EGGS = [_rect(B["EGG_LID"])]
CAR_RECT = _rect(B["CAR"])
