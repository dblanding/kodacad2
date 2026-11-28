"""Adds a result sanity check to the guarded Booleans (idempotent).
Run from the repo folder:  python3 boolean-sanity-check.py

A fuse can never be smaller than either of its inputs, nor bigger than
their sum (cut: between A-B and A; common: between 0 and the smaller).
OpenCascade sometimes reports success on degenerate input (equal-diameter
round bars, Nov 28) and hands back a shape with a whole bar missing. The
worker now reports the three volumes; safe_boolean rejects a result that
breaks those bounds, so nothing is changed and you get a message."""
import sys

def edit(path, pairs):
    s = open(path).read()
    changed = False
    for old, new in pairs:
        if new in s:
            continue
        if s.count(old) == 1:
            s = s.replace(old, new)
            changed = True
        else:
            sys.exit(f"{path}: anchor not found once: {old[:60]!r}")
    if changed:
        open(path, "w").write(s)
    print("updated" if changed else "already done", path)

edit("boolean_worker.py", [
    ("from OCP.BRepTools import BRepTools\n",
     "from OCP.BRepCheck import BRepCheck_Analyzer\n"
     "from OCP.BRepGProp import BRepGProp\n"
     "from OCP.BRepTools import BRepTools\n"
     "from OCP.GProp import GProp_GProps\n"),
    ('''OPS = {"fuse": BRepAlgoAPI_Fuse,''',
     '''def _vol(shape):
    """Absolute volume of `shape`, or None if it cannot be computed."""
    try:
        p = GProp_GProps()
        BRepGProp.VolumeProperties_s(shape, p)
        return abs(p.Mass())
    except Exception:
        return None


OPS = {"fuse": BRepAlgoAPI_Fuse,'''),
    ('''    print(json.dumps({"done": done, "errors": errors, "null": null}))


if __name__''',
     '''    info = {"done": done, "errors": errors, "null": null}
    if not null:
        # volumes for the caller's sanity check (see safe_boolean)
        info["va"], info["vb"], info["vr"] = _vol(a), _vol(b), _vol(res)
        try:
            info["valid"] = bool(BRepCheck_Analyzer(res).IsValid())
        except Exception:
            info["valid"] = None
    print(json.dumps(info))


if __name__'''),
])

edit("safe_boolean.py", [
    ('''def _describe_stop(status, verb, timeout, mem_limit):''',
     '''def check_result(op, info):
    """'' if the worker's volumes are consistent with `op`, else a short
    description of what is wrong. A fuse is at least as big as each input
    and at most their sum; a cut lies between A-B and A; a common between
    0 and the smaller input. The tolerance is loose on purpose (0.1 % of
    the combined volume): the failures this catches lose whole parts."""
    va, vb, vr = info.get("va"), info.get("vb"), info.get("vr")
    if va is None or vb is None or vr is None:
        return ""                       # cannot check
    eps = 1e-3 * (va + vb) + 1e-6
    if op == "fuse":
        lo, hi = max(va, vb) - eps, va + vb + eps
    elif op == "cut":
        lo, hi = max(va - vb, 0.0) - eps, va + eps
    else:                               # common
        lo, hi = -eps, min(va, vb) + eps
    if lo <= vr <= hi:
        return ""
    return (f"result volume {vr:.6g}, but it must lie between "
            f"{max(lo, 0.0):.6g} and {hi:.6g} (inputs {va:.6g} and "
            f"{vb:.6g})")


def _describe_stop(status, verb, timeout, mem_limit):'''),
    ('''            result = TopoDS_Shape()
            if not BRepTools.Read_s(result, po, BRep_Builder()) \\''',
     '''            bad = check_result(op, info)
            if bad:
                print(f"[safe_boolean] {op} rejected: {bad}; "
                      f"valid={info.get('valid')}")
                return None, (f"{verb} gave an inconsistent result "
                              f"(parts were lost) and it was discarded; "
                              f"nothing was changed. Equal-diameter round "
                              f"parts whose axes cross, or surfaces that "
                              f"only just touch, are the usual cause: "
                              f"change a diameter slightly, or overlap "
                              f"the parts a little more.")
            if info.get("valid") is False:
                print(f"[safe_boolean] {op}: result is not valid "
                      f"(BRepCheck), volumes look consistent")
            result = TopoDS_Shape()
            if not BRepTools.Read_s(result, po, BRep_Builder()) \\'''),
])
