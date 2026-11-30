"""Offline test of face_gap's arithmetic (no OCP needed):
    python3 test_face_gap.py   (from the repo folder)"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from face_gap import gap_to_face, gap_one


def plane(p, n):
    return {"kind": "plane", "p": p, "n": n}


def cyl(o, a, r, convex):
    return {"kind": "cylinder", "p": o, "a": a, "r": r, "convex": convex}


def close(x, y):
    return abs(x - y) < 1e-9


# top of a box (outward +z at z=5) to a plane at z=12: move up 7 (adds)
g, e = gap_one(plane((0, 0, 5), (0, 0, 1)), plane((3, 4, 12), (0, 0, -1)))
assert close(g, 7.0) and not e, (g, e)
# same face, target below at z=2: move -3 (removes)
g, e = gap_one(plane((0, 0, 5), (0, 0, 1)), plane((0, 0, 2), (0, 0, 1)))
assert close(g, -3.0), g
# a wall facing -x at x=0, target plane at x=-4: outward is -x, so +4
g, e = gap_one(plane((0, 1, 1), (-1, 0, 0)), plane((-4, 9, 9), (1, 0, 0)))
assert close(g, 4.0), g
# tilted target is refused with a message
g, e = gap_one(plane((0, 0, 5), (0, 0, 1)), plane((0, 0, 9), (0, 0.0995037, 0.9950372)))
assert g is None and "tilted" in e, (g, e)
# boss radius 5 -> target radius 8: +3; hole radius 5 -> 8: -3
ax = (0, 0, 1)
g, e = gap_one(cyl((0, 0, 0), ax, 5, True), cyl((0, 0, 7), ax, 8, True))
assert close(g, 3.0), g
g, e = gap_one(cyl((0, 0, 0), ax, 5, False), cyl((0, 0, 7), ax, 8, False))
assert close(g, -3.0), g
# opposite axis direction is still coaxial
g, e = gap_one(cyl((0, 0, 0), ax, 5, True), cyl((0, 0, 1), (0, 0, -1), 4, True))
assert close(g, -1.0), g
# offset axes refused
g, e = gap_one(cyl((0, 0, 0), ax, 5, True), cyl((1, 0, 0), ax, 8, True))
assert g is None and "coaxial" in e, e
# skew axes refused
g, e = gap_one(cyl((0, 0, 0), ax, 5, True), cyl((0, 0, 0), (1, 0, 0), 8, True))
assert g is None and "parallel" in e, e
# mixed kinds refused
g, e = gap_one(plane((0, 0, 0), ax), cyl((0, 0, 0), ax, 8, True))
assert g is None and "cannot join" in e, e
# several faces: same gap OK, different gaps refused
t = plane((0, 0, 12), (0, 0, -1))
g, e = gap_to_face([plane((0, 0, 5), ax), plane((9, 9, 5), ax)], t)
assert close(g, 7.0), (g, e)
g, e = gap_to_face([plane((0, 0, 5), ax), plane((9, 9, 6), ax)], t)
assert g is None and "different distance" in e, e
g, e = gap_to_face([], t)
assert g is None
print("face_gap: all arithmetic checks passed")

# ---- tilt_plan (pure arithmetic)
import math
from face_gap import tilt_plan


def check_tilt(src, tgt, hinge_on):
    plan, e = tilt_plan(src, tgt)
    assert plan is not None, e
    hp, nf, nt = plan["hinge"], src["n"], plan["nt"]
    dot3 = lambda a, b: a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
    assert abs(dot3(nf, hp) - dot3(nf, src["p"])) < 1e-9      # on src plane
    assert abs(dot3(nt, hp) - plan["dt"]) < 1e-9              # on target plane
    assert abs(dot3(plan["D"], nf) * 0 + dot3(plan["D"], plan["D"]) - 1) < 1e-9
    assert abs(dot3(plan["D"], nf)) < 1e-9                    # D lies in the face
    for k in range(3):
        assert hinge_on[k] is None or abs(hp[k] - hinge_on[k]) < 1e-9
    return plan


th = math.radians(15)
# the probe's case A: top at z=20, target through the edge (x=-20, z=20)
plan = check_tilt(plane((0, 0, 20), (0, 0, 1)),
                  plane((-20, 0, 20), (-math.sin(th), 0, math.cos(th))),
                  (-20, None, 20))
assert abs(plan["theta"] - th) < 1e-12
assert abs(plan["D"][0] - 1.0) < 1e-12        # the probe's winning +D
# a target normal pointing the other way gives the same plan
plan2, e = tilt_plan(plane((0, 0, 20), (0, 0, 1)),
                     plane((-20, 0, 20), (math.sin(th), 0, -math.cos(th))))
assert plan2 is not None and abs(plan2["theta"] - th) < 1e-12
# parallel -> (None, "") ; too steep -> message
assert tilt_plan(plane((0, 0, 1), (0, 0, 1)), plane((0, 0, 9), (0, 0, 1))) == (None, "")
pl, e = tilt_plan(plane((0, 0, 1), (0, 0, 1)),
                  plane((0, 0, 9), (math.sin(math.radians(85)), 0,
                                    math.cos(math.radians(85)))))
assert pl is None and "not supported" in e, e
print("face_gap: tilt arithmetic checks passed")
