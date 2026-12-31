"""Logical (Qt) pixels <-> device (OCCT view) pixels. Plain Python.

Qt reports mouse positions in LOGICAL pixels. KodaCAD sizes the OCCT window
in DEVICE pixels (logical size * devicePixelRatio), and everything OCCT
takes in pixels -- MoveTo, ConvertWithProj, Convert, SetPixelTolerance --
counts device pixels. With a ratio of 1.0 (the usual case on Linux) the two
are the same; on a scaled display (a 4K monitor at 150% or 200%) a logical
position must be multiplied by the ratio first, or picking lands up and to
the left of the cursor.
"""
import math


def sane_ratio(dpr):
    """A usable device pixel ratio: 1.0 for anything missing or odd."""
    try:
        r = float(dpr)
    except (TypeError, ValueError):
        return 1.0
    if math.isnan(r) or math.isinf(r) or r <= 0.0:
        return 1.0
    return r


def to_device(x, y, dpr):
    """Logical (x, y) -> whole device pixels (rounded, not truncated)."""
    r = sane_ratio(dpr)
    return int(round(x * r)), int(round(y * r))


def scaled_pixels(base, dpr):
    """A logical pixel distance (e.g. the 12 px catch radius) in device
    pixels; at least 1."""
    return max(1, int(round(base * sane_ratio(dpr))))
