"""xform2d.py -- move / rotate / array 2D profile geometry (plain Python).

No OCP or Qt here, so it can be checked offline (test_xform2d.py).
A "prim" is the plain-data description of one profile element, in the
workplane's (u, v) coordinates -- the same dicts workplane.py keeps:

    {"type": "line",   "p1": [u, v], "p2": [u, v]}
    {"type": "circle", "c": [u, v], "r": r}
    {"type": "arcc2p", "pc": [u, v], "ps": [u, v], "pe": [u, v]}
    {"type": "arc3p",  "ps": [u, v], "pe": [u, v], "p3": [u, v]}

Moves and rotations preserve an arc's sense (counter-clockwise from its
start to its end), so the points can simply be transformed.

Number = the TOTAL number of items INCLUDING the original, as in the 3D
arrays: Number 1 means a plain move (the original itself is moved);
Number 6 at 60 degrees leaves the original where it is and makes five
copies, at 60, 120, 180, 240 and 300 degrees.
"""
import math

_POINT_KEYS = {
    "line": ("p1", "p2"),
    "circle": ("c",),
    "arcc2p": ("pc", "ps", "pe"),
    "arc3p": ("ps", "pe", "p3"),
}


def _map_points(prim, fn):
    t = prim["type"]
    if t not in _POINT_KEYS:
        raise ValueError(f"unknown profile element type {t!r}")
    new = dict(prim)
    for key in _POINT_KEYS[t]:
        u, v = prim[key]
        nu, nv = fn(float(u), float(v))
        new[key] = [nu, nv]
    return new


def translate_prim(prim, du, dv):
    return _map_points(prim, lambda u, v: (u + du, v + dv))


def rotate_prim(prim, angle_deg, center):
    a = math.radians(angle_deg)
    c, s = math.cos(a), math.sin(a)
    cu, cv = float(center[0]), float(center[1])

    def fn(u, v):
        x, y = u - cu, v - cv
        return cu + c * x - s * y, cv + s * x + c * y
    return _map_points(prim, fn)


def _check_number(n):
    if int(n) != n or n < 1:
        raise ValueError("The total number must be a whole number, "
                         "1 or more.")
    return int(n)


def translate_sets(prims, n, du, dv):
    """Return (sets, is_move). sets is a list of prim lists: for n == 1
    one set (the moved elements, replacing the originals); for n >= 2 the
    n-1 copies at k * (du, dv), k = 1 .. n-1 (originals stay)."""
    n = _check_number(n)
    if abs(du) < 1e-12 and abs(dv) < 1e-12:
        raise ValueError("The two points are the same: nothing to move.")
    ks = [1] if n == 1 else range(1, n)
    return ([[translate_prim(p, k * du, k * dv) for p in prims]
             for k in ks], n == 1)


def rotate_sets(prims, n, angle_deg, center):
    """As translate_sets, rotating by k * angle_deg about center."""
    n = _check_number(n)
    if abs(math.fmod(angle_deg, 360.0)) < 1e-9:
        raise ValueError("The angle is zero (or a whole turn): "
                         "nothing to rotate.")
    ks = [1] if n == 1 else range(1, n)
    return ([[rotate_prim(p, k * angle_deg, center) for p in prims]
             for k in ks], n == 1)


def parse_entry(text, unitscale=1.0):
    """Classify a typed line: ('empty',) / ('num', x) / ('pt', (u, v)) /
    ('bad',). A point is 'x,y' scaled by unitscale, like the other 2D
    tools; a plain number is not scaled."""
    text = (text or "").strip()
    if not text:
        return ("empty",)
    if "," in text:
        try:
            xs, ys = text.split(",")
            return ("pt", (float(xs) * unitscale, float(ys) * unitscale))
        except ValueError:
            return ("bad",)
    try:
        return ("num", float(text))
    except ValueError:
        return ("bad",)
